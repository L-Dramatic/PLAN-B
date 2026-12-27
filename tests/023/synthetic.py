"""Synthetic regression. Execute via freeze on a new run."""
import sys,subprocess,itertools,tempfile,random
from pathlib import Path
sys.path.insert(0,'src/023')
from allocate import *
from score import stage_b,align,query
from results import judge,change,cap,combine,pair_table,stats,decompose
from independent import rescan

def rejects(fn):
    try:
        fn()
    except (ValueError,KeyError,AssertionError,PermissionError):
        return True
    return False

def write(path,data):
    put(path,b''.join((json.dumps(r)+'\n').encode() for r in data))

def toyq(n):
    return [' q'+str(i)+' ' for i in range(80) if split(' q'+str(i)+' ')%3==0][n]

def fixture(root,variant):
    candidates=[]
    for j,values in enumerate(([-1,-1.125,-1.25,-1.375],[-1,-1.5,-1.75,-2])):
        for i,v in enumerate(values):
            candidates.append(dict(step=117+j,input=toyq(j),uid=str(j),output=str(i),score=1,
                logp_mean=v,prompt_length=2,response_length=1))
    write(root/A[116],candidates[:4])
    write(root/A[117],candidates[4:])
    write(root/TEACH,candidates[::4])
    for j,(a,b) in enumerate(zip([3,4,3,1],[2,1,1,3])):
        winners=[0,5] if variant else [a-1,b+3]
        scores=[dict(source_row=i,candidate_id=cid(r),student_logp_mean=0 if i in winners else -i-1)
                for i,r in enumerate(candidates)]
        write(root/B[2*j],scores)
        write(root/B[2*j+1],[dict(candidates[i],student_logp_mean=0) for i in winners])

def isolated(root):
    parts=A[116:118]
    ev=fence(root,parts+[TEACH])
    try:
        (root/B[0]).open('rb')
    except PermissionError:
        pass
    assert ev['denied']==1
    it=iter(range(9))
    x=stage_a(root,parts,lambda:f'{next(it):024x}')
    rescan(root,parts,x[0],x[2])
    assert set(ev)==set(parts+[TEACH,'denied']) and ev['denied']==1
    put(root.parent/(root.name+'.bin'),pickle.dumps(x))
    save(root.parent/(root.name+'.json'),ev)

def toy(root):
    outputs=[]
    for i in range(2):
        f=root/str(i)
        fixture(f,i)
        subprocess.run([sys.executable,'-B',__file__,str(f)],check=True,timeout=30)
        b=(root/(str(i)+'.bin')).read_bytes()
        bundle,flow,costs,info=pickle.loads(b)
        assert flow[0]['m']==flow[0]['e']==1
        assert all(x['rows']==4 and x['proxy']==12 for x in costs if x['domain']=='C' and x['rule'] in ['K2',*SW])
        obs=[stage_b(bundle,f/B[2*j],f/B[2*j+1],s,costs)[0][2] for j,s in enumerate(STUDENTS)]
        qs,pairs=bundle[-2:]
        combine(qs,obs)
        table=pair_table(pairs,qs)
        tab=defaultdict(list)
        decompose(tab,'C',table,2)
        stats(tab,'C',list(qs.values()))
        summary=tab['summary'][0]
        if i==0:
            assert (table[0]['g'],table[0]['l'])==(3,1)
            assert summary['K2']==50 and summary['delta']==25 and all(summary[k]==75 for k in SW)
            assert [table[0]['w'+str(i)] for i in range(4)]==[0,1,1,0]
            assert cap([2],1)==(2,2) and tab['bounds'][-1]['individual_gain']==25
        else:
            assert table[0]['w']==-4 and cap([-4],1)==(0,-4) and summary['delta']==-50
        outputs.append(dict(A=hashlib.sha256(b).hexdigest(),access=read(root/(str(i)+'.json')),
            scores=sha(f/B[0]),ranks=[[r['rank'] for r in v.values()] for v in obs],delta=summary['delta']))
    assert outputs[0]['A']==outputs[1]['A'] and outputs[0]['scores']!=outputs[1]['scores'] and outputs[0]['ranks']!=outputs[1]['ranks']
    return outputs

def boundary():
    def fixture_plan(gaps,extra=0,sizes=None):
        pool={}
        data=[]
        for i,(g,l) in enumerate(gaps):
            n=sizes[i] if sizes else 4
            pool[i]=[]
            for j,t in enumerate(([0.,-float(g),-float(g),-float(l)]+[-3.]*5)[:n]):
                pool[i].append(len(data))
                data.append(dict(t=t,c=2+(extra if i==0 and j==3 else 0),s=117))
        it=iter(range(100))
        return plan(data,pool,{q:q*3 for q in pool},lambda:next(it))
    a,b=(.125,.375),(.5,1)
    assert fixture_plan([a,b])[1][0]['P23']==1
    assert not fixture_plan([a,b],1)[1][0]['cost_ok']
    assert fixture_plan([(.125,.5),b])[2][0]['m']==0
    assert fixture_plan([a,a])[2][0]['e']==0
    q,p,flow,_=fixture_plan([a,(.125,.5),b,b])
    assert flow[0]['m']==1 and flow[0]['e']==2 and p[0]['Dm']==1 and p[1]['Dm']==0
    # Tie in d2 is broken by h. Average across all allowed one-pair subsets.
    for values in [(3,-2),(5,9),(-6,0)]:
        assert sum(z['U']*v for z,v in zip(p,values))==F(sum(map(sum,itertools.combinations(values,1))),2)
    q,p,flow,_=fixture_plan([a]*6,sizes=[1,2,3,4,8,9])
    assert [q[i]['k']['K4'] for i in q]==[0,2,3,4,4,4] and q[4]['role']=='single'
    assert q[5]['k']['K8']==8 and flow[0]['middle']==1
    assert support([dict(N=100,m=1),dict(m=1)]) and not support([dict(N=101,m=1),dict(m=1)])
    assert not support([dict(N=100,m=1),dict(m=0)])
    # A tempting swap across domains is never formed.
    data=[dict(s=117,t=-float(j)*g,c=2) for g in [.125,.5] for j in range(4)]
    it=iter(range(10))
    separate=plan(data,{0:list(range(4)),1:list(range(4,8))},{0:0,1:1},lambda:next(it))
    assert not separate[1] and all(x['middle']==1 for x in separate[2])
    assert cap([-3,-1,1],2)==(1,0)
    assert change(0,0)==0 and change(0,1)==NA
    conditions=[1,1,1,.01,3,.01,3,1,.5,.01,0]
    assert judge(*conditions)==7
    for i,target in enumerate([3,3,4,4,4,4,5,5,6,6,6]):
        args=conditions.copy()
        args[i]=0 if i!=10 else -1
        assert judge(*args)==target

def inputs(root):
    assert key(dict(input='  x ',question_key=''))=='  x '
    assert rejects(lambda:key(dict(input='')))
    for bad in [0,-1,1.25,math.nan,math.inf,None]:
        assert rejects(lambda:cost(dict(prompt_length=1,response_length=bad)))
    assert rejects(lambda:cost(dict(response_length=1)))
    r=dict(input=' q ',output='x',step=1,uid='t',score=1,logp_mean=-1,response_length=1,prompt_length=1)
    write(root/A[0],[r,dict(r,output='z'),dict(r,uid='none',input='none',score=0)])
    write(root/A[1],[dict(r,step=2,uid='p')])
    data,pool,prompts,_,_=scan(root,A[:2])
    assert pool=={' q ':[0,1,2]} and 'none' in prompts and rejects(lambda:unique(data,pool))
    assert len({x['s'] for x in data})==2 and all(x['s']<=117 for x in data)
    write(root/A[2],[dict(r,step=3,question_key='alien')])
    assert rejects(lambda:scan(root,A[:3]))
    assert rejects(lambda:official(root/A[1],{' q ':0},data,prompts))
    scores=[dict(candidate_id='t',source_row=i,student_logp_mean=-1) for i in [1,2]]
    d=[dict(cid='t')]*2
    aligned=align(scores,d)
    assert query([1,0],2,aligned)==0
    for bad in [scores[::-1],scores[:1],scores+[dict(scores[0],source_row=3)], [dict(scores[0],student_logp_mean=math.inf),scores[1]]]:
        assert rejects(lambda:align(bad,d))
    ids=[0,1,2,3]
    masks=[{0:(-2,0),1:(-1,1),2:(v,2),3:(-4,3)} for v in [-3,0]]
    assert [query(ids,2,s) for s in masks]==[1,1] and [query(ids,4,s) for s in masks]==[1,2]
    assert query(ids,0,{})==0 and query(ids,2,aligned)==0

def test():
    boundary()
    with tempfile.TemporaryDirectory(dir=P) as folder:
        inputs(Path(folder)/'errors')
        evidence=toy(Path(folder))
    return dict(fixtures=evidence,boundary=True,invalid_rejected=True,restricted_access=True,
        exact_budget=True,teacher_order=True,masked=True,U_enumerated=True,toy_g=3,toy_l=1,decision_branches='2 through 7')

if __name__=='__main__':
    isolated(Path(sys.argv[1]))
