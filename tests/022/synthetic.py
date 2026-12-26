from common import *
from choice import actions,thresholds,teacher,positive,question,split,cid
from stageB import align
from fetch import row_count
from metrics import compare,bounds,boot,judge
from fractions import Fraction as F

def fails(f):
    try:
        f()
    except (ValueError,KeyError,AssertionError):
        return True
    return False

def tests():
    assert thresholds([(F(a,10),F(b,10)) for a,b in [(-9,-8),(-5,-2),(-3,-1)]])==(F(1,5),F(3,10))
    assert thresholds([(F(0),F(1)),(F(0),F(2))])==(F(3,2),F(3,2))
    assert F(1,5)<F(1,4)<F(3,10)
    assert sum(map(row_count,range(1,235)))==239592
    assert row_count(23)==1023 and row_count(53)==1013
    assert all(fails(lambda:teacher(v)) for v in [{},{'logp_mean':float('nan')},{'logp_mean':float('inf')}])
    assert teacher(dict(logp_mean=-.9,behavior_logp_mean='',rollout_logp_mean=-.5))==-.5
    assert not positive({'score':0}) and fails(lambda:positive({'score':'1'}))
    assert fails(lambda:positive(dict(score=1,acc=0)))
    assert question(dict(input=' a\n',question_key=''))==' a\n'
    assert fails(lambda:question(dict(input='')))
    assert split(' a')!=split('a')
    row=dict(step=117,uid='u',input='x',output='a')
    ids=[cid(row),cid(row),cid(dict(row,step=118,uid='next')),cid(dict(row,output='b'))]
    assert ids[0]!=ids[2]
    a=[('x',r,i,b'a' if j<3 else b'b',-.5,10 if j==3 else 100) for j,(r,i) in enumerate(zip([117,117,118,118],ids))]
    scores=[dict(source_row=i,candidate_id=ids[j],student_logp_mean=v) for i,(j,v) in enumerate([(2,-.2),(0,-.4),(1,-.3),(3,-.1)])]
    v,w,seq=align(scores,a)
    assert seq==[2,0,1,3] and w['x']==3 and v[3]==-.1
    assert align([dict(r,student_logp_mean=-.4) for r in scores],a)[1]['x']==2
    assert all(fails(lambda:align(z,a)) for z in [scores[::-1],scores[:-1],scores+[dict(scores[0],source_row=9)],
           [dict(scores[0],student_logp_mean=float('nan'))]+scores[1:]])
    # Fixed synthetic split. First physical occurrence survives repeated candidates.
    raw=[]
    pools={}
    digest={}
    for i in range(386):
        q='a'+str(i)
        digest[q]=3*i+(i>=128)
        pools[q]=[]
        for step in ([117,118] if i<384 else ([117] if i==384 else [118])):
            x=(q,step,'x',b'v',-.5 if step==117 else -.25,5)
            pools[q].append(len(raw))
            raw.append(x)
    def run(unseen):
        return actions(raw,pools,5,digest)
    act,c,e,t,groups=run(scores)
    assert pickle.dumps(run(scores))==pickle.dumps(run(scores[::-1]))
    assert len(c)==128 and len(e)==256 and not set(c)&set(e)
    assert all(act[q]['rules']['P']==act[q]['rules']['M']==act[q]['rules']['Q']==0 and act[q]['rules']['R']==1 for q in e)
    assert all(act[q]['same'] for q in e)
    assert set(act['a384']['rules'].values())=={0} and set(act['a385']['rules'].values())=={1}
    doubled=actions(raw,{q:z*2 for q,z in pools.items()},5,digest)
    assert all(act[q].get('rules')==doubled[0][q].get('rules') for q in pools)
    assert not actions(raw,pools,5,{q:1 for q in pools})[1]
    def toy(i,hits):
        return dict(qid=str(i),both=bool(hits),same=False,cell='11',P=0,R=1,E=0,L=1,S=0,G=1,N=1,M=0,U=F(1,2),Q=0,
            details=[dict(Ehit=k,Lhit=1-k if hits else NA) for k in (hits or [1]*4)])
    data=[toy(0,[1]*4),toy(1,[1,0,0,0])]
    d=compare(data,'dual')
    assert d['D']==25 and bounds(data,'dual')['shared_gain']==50
    assert compare(data+[toy(2,[]),toy(3,[])],'plus')['D']==F(25,2)
    assert compare([dict(r,details=r['details'][::-1]) for r in data],'dual')==d
    assert boot(data)==boot(data[::-1])
    student=[(1,.1,.1)]*4
    probe=dict(D=3,DF=2,DQ=1,n=1)
    assert judge(probe,dict(D=F(3,10)),dict(PRlow=1),F(3,10),student,[probe]*4)['stage']==7
    assert judge(probe,probe,dict(PRlow=0),1,student,[probe]*4)['stage']==4
    return dict(delta2=25,cap=50,deltaPlus=12.5,median_P='1/5',median_M='3/10',student_permutation='identical',
      tested='uid, duplicate FIFO, same output, missing, short, invalid, ties, single, empty, full pool third, step, comparison, seed, gate')
