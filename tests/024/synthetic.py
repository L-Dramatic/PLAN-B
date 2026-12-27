"""Synthetic regression only. No access to the project's historic caches."""
import sys,tempfile,copy,itertools
from pathlib import Path
sys.path.insert(0,'src/024')
from teacher import *
from independent import rescan,compare
from service import stage_b,release,evaluate_one,align,charge
from metrics import gate,dynamic,cap,bootstrap,cross,overall,ratio

def rejects(fn):
    try:
        fn()
    except (AssertionError,KeyError,ValueError,PermissionError,StopIteration):
        return True
    return False

def write(file,records):
    put(file,b''.join((json.dumps(v)+'\n').encode() for v in records))

def fixture(root):
    keys=[f' q{i} ' for i in range(40) if split(f' q{i} ')%3==0][:2]
    data=[]
    for i,arr in enumerate([[-1.,-1.5,-1.625,-1.75],[-1.,-1.125,-1.375,-1.75]]):
        for rank,t in enumerate(arr):
            data.append(dict(input=keys[i],uid=str(i),step=117+i,output=str(rank),score=1,logp_mean=t,prompt_length=1,response_length=2))
    write(root/A[116],data[:4])
    write(root/A[117],data[4:])
    write(root/TEACH,data[::4])
    for i,vals in enumerate([[-2,-1,-3,0,-1,-2,-3,-4],[-2,-1,-3,-4,-1,-2,0,-4],
                             [-1,-2,-3,0,-1,-2,-3,-4],[-1,-2,-3,-4,-1,-2,0,-4]]):
        write(root/SCORE[i],[dict(candidate_id=cid(x),source_row=j,student_logp_mean=vals[j]) for j,x in enumerate(data)])
        win=[max(range(b,b+4),key=lambda j:vals[j]) for b in [0,4]]
        write(root/GOLD[i],[dict(data[k],student_logp_mean=vals[k]) for k in win])

def isolated(root):
    parts=A[116:118]
    ev=fence(root,parts+[TEACH])
    for name in [SCORE[0],GOLD[0]]:
        try:
            (root/name).open('rb')
        except PermissionError:
            continue
        raise AssertionError('stage leak')
    it=iter(range(5))
    b,z,p,i=stage_a(root,parts,lambda:f'{next(it):024x}')
    alt=rescan(root,parts,b,z)
    compare(alt,p)
    assert ev['denied']==2
    put(root.parent/'toy.bin',pickle.dumps((b,z,p,alt,ev)))

def end_to_end(folder):
    root=folder/'toy'
    fixture(root)
    sp.run([sys.executable,'-B',__file__,str(root)],check=True,timeout=45)
    bundle,view,pure,alt,ev=pickle.loads((folder/'toy.bin').read_bytes())
    students=[stage_b(bundle,view,pure,root/SCORE[j],probe=True) for j in range(4)]
    plans,flags,caches=zip(*students)
    a,b=list(view)
    assert plans[0]==plans[1] and caches[0][0]==caches[1][0] and caches[0][1]!=caches[1][1]
    assert plans[0]['P24'][0]=={a:4,b:2} and plans[0]['T1ref'][0]=={a:3,b:3}
    assert plans[2]['P24'][0]=={a:3,b:3} and flags[0][a]==1 and flags[2][a]==0
    assert all(p[k]==pure[k] for p in plans for k in PURE)
    # Recompute in swapped order, without access to another student's cache.
    perm=[2,0,3,1]
    changed=[stage_b(bundle,view,pure,root/SCORE[j])[0] for j in perm]
    assert changed==[plans[j] for j in perm]
    locked=pickle.dumps([p['P24'] for p in plans])
    selected=[release(bundle,p,c,probe=True)[0] for p,c in zip(plans,caches)]
    assert pickle.dumps([p['P24'] for p in plans])==locked
    obs=[evaluate_one(bundle,alt,p,f,c,sel,root/GOLD[j])[0]
         for j,(p,f,c,sel) in enumerate(zip(plans,flags,caches,selected))]
    matrix=[]
    for j in range(4):
        expected=([1,-1,1,-1][j])
        shifts=[sum(cross(q,j,obs,plans)[owner]['H']-obs[j][q]['K3']['H'] for q in view) for owner in range(4)]
        assert shifts==[expected,expected,0,0]
        for q in view:
            assert cross(q,j,obs,changed)==[cross(q,j,obs,plans)[v] for v in perm]
        matrix.append(shifts)
    assert [sum(obs[j][q]['P24']['H']-obs[j][q]['K3']['H'] for q in view) for j in [0,1]]==[1,-1]
    for col in ['cost','t']:
        v=copy.deepcopy(view)
        v[a][col][3]=4 if col=='cost' else -1.875
        actions,events=make_plan(v,'P24',flags[0])
        assert actions=={a:3,b:3}
        assert events[0][-2:]==([1,0] if col=='cost' else [0,None])
    assert all(x['rows']==6 and x['proxy']==18 for x in charge(view,0,plans[0]) if x['rule'] in SW+['K3'])
    return dict(A_opens=ev,plan_digests=[hashlib.sha256(pickle.dumps(p)).hexdigest() for p in plans],
        different_scores=[sha(root/k) for k in SCORE],net_by_owner=matrix,probe=['A score and official denied','isolated planner full scores and old table denied','reranker k+1 denied'],permutation=True)

def tests():
    assert [dynamic(x) for x in [[4,4],[4,4,4],[4,4,4,2]]]==[1,1,2]
    for n in range(7):
        for ranks in itertools.product([1,3,4],repeat=n):
            assert dynamic(ranks)==cap(ranks.count(4),ranks.count(1))
    assert ratio(1,0)==NA and ratio(0,0)==0
    assert support({'C':147,'V':1}) and not support({'C':146,'V':1}) and not support({'C':147,'V':0})
    g=[1,1,.1,3,.1,3,1,1,.5,.1,0,.1,.1,.1]
    assert gate(*g)==7
    for i,stage in enumerate([2,3,3,3,3,4,4,4,5,5,5,6,6,6]):
        t=g.copy()
        t[i]=-1 if i==10 else 0
        assert gate(*t)==stage
    assert batches([],lambda:0)=={}
    for n in [64,65]:
        ids=iter(range(3))
        assert sorted(Counter(batches(map(str,range(n)),lambda:next(ids)).values()).values())==([64] if n==64 else [1,64])
    assert rejects(lambda:batches(['x','x'],lambda:0))
    assert key(dict(input=' x ',question_key=''))==' x '
    assert split('x')!=split(' x')
    for v in [-1,0,1.5,None,math.nan,math.inf]:
        assert rejects(lambda:cost(dict(prompt_length=v,response_length=1)))
    assert rejects(lambda:cost({}))
    rec=[dict(source_row=i,candidate_id='same',student_logp_mean=-2) for i in range(2)]
    data=[dict(cid='same')]*2
    assert align(rec,data)=={0:(-2,0),1:(-2,1)}
    for bad in [rec[:1],rec[::-1],rec+[dict(rec[0],source_row=3)], [dict(rec[0],student_logp_mean=math.nan),rec[1]], [dict(rec[0],candidate_id='bad'),rec[1]]]:
        assert rejects(lambda:align(bad,data))
    assert worker('rank',{'q':[[-1,2],[-1,1]],'x':[]},True)=={'q':2,'x':1}
    v={str(i):dict(n=n,batch_id='b',h=i,hash=i,t=[-1.]*min(n,4),cost=[3]*n) for i,n in enumerate([1,2,3,4,4,5])}
    assert list(make_plan(v,'K3')[0].values())==[0,2,3,3,3,3]
    assert list(make_plan(v,'Hash')[0].values())==[0,2,3,4,3,2]
    assert list(make_plan(v,'T1ref')[0].values())==[0,2,3,3,3,3]
    assert make_plan({},'T1ref')==({},[])
    assert make_plan(v,'Flip',{k:int(k!='5') for k in v})[1][0][1:3]==['3','5']
    v['5']['batch_id']='different'
    assert make_plan(v,'Hash')[0]['5']==3
    for best in ['Hash','Gap']:
        assert overall({k:int(k==best) for k in RULES+['X']},1)['F']==best
    tiny={b:[dict({k:dict(H=int(k==name),J=1.) for k in RULES+['X']},student=s) for i in range(n) for s in STUDENTS]
          for b,n,name in [('a',64,'T1ref'),('b',1,'Flip')]}
    draws=bootstrap(tiny,30)
    assert {r['N'] for r in draws}=={2,65,128} and all(r['gamma']==(-100 if r['N']!=65 else F(-6400,65)) for r in draws)
    with tempfile.TemporaryDirectory(dir=P) as folder:
        root=Path(folder)
        r=dict(step=1,input='Y',uid='u',output='x',prompt_length=2,response_length=2,score=1,logp_mean=-1)
        write(root/A[0],[r,dict(r,output='z'),dict(r,uid='none',input='no',score=0)])
        write(root/A[1],[dict(r,step=2,uid='v')])
        a,pool,prompts,_,_=scan(root,A[:2])
        assert pool=={'Y':[0,1,2]} and len(prompts)==2 and rejects(lambda:unique(a,pool))
        assert rejects(lambda:unique([a[0],a[0]],{'Y':[0,1]}))
        write(root/A[2],[dict(r,step=3,logp_mean=None)])
        assert rejects(lambda:scan(root,A[2:3]))
        write(root/A[3],[dict(r,step=4,question_key='another')])
        assert rejects(lambda:scan(root,[A[0],A[3]]))
        evidence=end_to_end(root)
    return dict(e2e=evidence,dp_exhaustive_through=6,boundaries=True,tail=True,F_reselected=True,invalid_rejected=True)

if __name__=='__main__':
    isolated(Path(sys.argv[1]))
