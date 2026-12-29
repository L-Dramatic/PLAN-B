"""Toy vectors only. No cache, model or scoring labels."""
from pathlib import Path
import sys,random,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src/038'))
from unittest.mock import patch
import numpy as np
from solver import objective,penalty,independent,design,optimize,solve
from prepare import plan,projection,restore,blocks
from evaluate import group_edges,ledger,average,pair_gaps
from predict import predict,match
from fractions import Fraction as F
import common,evaluate

def reject(fn,*args):
    try:
        fn(*args)
    except (AssertionError,ValueError,KeyError,PermissionError,FileNotFoundError):
        return
    raise AssertionError('invalid input accepted')

def close(a,b,tol=1e-9):
    assert np.allclose(a,b,rtol=tol,atol=tol)

def loop(w,U,ix,arm):
    n=len(U)//2
    Q=np.zeros((len(w)+1,)*2)
    seen=set()
    for group in ix:
        for i in group:
            for j in group:
                if arm=='P' or (arm=='J')!=(i==j):
                    continue
                for d in [0,1]:
                    key=(i,j,d)
                    assert key not in seen
                    seen.add(key)
                    v=U[2*i+d]-U[n+2*j+d]
                    Q+=np.outer(v,v)
    assert len(seen)==n*dict(P=0,J=1,L=len(ix[0])-1)[arm]
    Q/=max(len(seen),1)
    v=np.r_[1.,w]
    val=(w@w+v@Q@v)/8
    g=(w+(Q@v)[1:])/4
    H=(np.eye(len(w))+Q[1:,1:])/4
    for row in U:
        z=row[1:]
        p=1/(1+np.exp(v@row))
        val+=4*np.log1p(np.exp(-v@row))/len(U)
        g-=4*p*z/len(U)
        H+=4*p*(1-p)*np.outer(z,z)/len(U)
    return val,g,H,Q

def math_tests(rng):
    for h in [2,3,16]:
        n=2*h
        ix=rng.permutation(n).reshape(2,h)
        Z=rng.normal(size=(4*n,5))
        w=rng.normal(size=4)
        sc,U=design(Z)
        a,b=np.split(U,2)
        close(penalty(a,a,ix,'J'),penalty(a,a,ix,'P'))
        const=b.copy()
        for block in ix:
            for d in (0,1):
                const[2*block+d]=b[2*block[0]+d]
        close(penalty(a,const,ix,'J'),penalty(a,const,ix,'L'))
        for arm in 'PJL':
            Q=penalty(a,b,ix,arm)
            L,g,H=objective(w,U,Q)
            ref=loop(w,U,ix,arm)
            for x,y in zip((L,g,H,Q),ref):
                close(x,y)
            assert min(np.linalg.eigvalsh(H))>=.25-1e-12
            obj,grad,_=independent(Z,ix,arm,w,sc)
            close(obj,L)
            close(grad,g)
            for x,y in zip(objective(w,np.vstack((b,a)),penalty(b,a,ix,arm)),(L,g,H)):
                close(x,y)
            t=1.e-5
            e=rng.normal(size=4)
            p=objective(w+t*e,U,Q)
            m=objective(w-t*e,U,Q)
            close((p[0]-m[0])/(2*t),g@e,1e-6)
            close((p[1]-m[1])/(2*t),H@e,1e-6)
            v,err=solve(H,g)
            close(v,np.linalg.solve(H,-g))
            for x in objective(w*1e5,U,Q):
                assert np.isfinite(x).all()
            trace=[]
            W,out=optimize(Z,ix,arm,trace.append)
            assert out['gradient']<=1e-7 and len(trace)==out['updates']+1
            for event in trace[:-1]:
                for j,loss in enumerate(event['attempts']):
                    assert (loss<=event['objective']+1e-4*2**(-j)*event['slope'])==(j==len(event['attempts'])-1)
    reject(design,np.zeros((4,5)))
    reject(design,np.full((4,5),np.nan))
    reject(penalty,a,b,np.zeros_like(ix),'L')
    fake=[(7,7),(2,5),(2,2),(6,3),(4,4),(3,6),(1,9),(6,5)]
    assert blocks(list(map(str,range(8))),fake,2,2).tolist()==[[2,1],[5,6],[4,3],[7,0]]

def routing(rng):
    keys=[dict(key=str(i),answer_pair=[str(i)],hashes={k:str(i) for k in
          ['criteria_x','criteria_y','response_a','response_b','scenario_x','scenario_y']}) for i in range(12)]
    order=list(range(96))
    random.Random(38038).shuffle(order)
    inv=[order.index(i) for i in range(96)]
    m=dict(order=order,inverse=inv,keys=keys,tokens=[5]*96,hashes=list(range(96)))
    routes,_=plan(m,3)
    rank=sorted(range(12),key=lambda i:hashlib.sha256(('plan-b-035-v1|'+str(i)).encode()).hexdigest())
    assert routes[0]['eval']==sorted(rank[:3])
    reject(plan,dict(m,hashes=[1]*96),3)
    reject(plan,dict(m,keys=[dict(keys[0],answer_pair=keys[1]['answer_pair']),*keys[1:]]),3)
    reject(plan,dict(m,order=order[:-1]),3)
    physical=rng.normal(size=(96,5))
    z,_=restore(physical,m)
    route=routes[0]
    alt=z.copy()
    alt.reshape(12,8,-1)[route['eval']]=-999
    for kind in 'PJL':
        def train(x,change):
            ids=route['train']
            lens=[(i,10) if not change or i in ids else (999,1) for i in range(12)]
            ix=blocks([keys[i]['key'] for i in ids],[lens[i] for i in ids],1,3)
            data=np.vstack([projection(x,ids,k) for k in 'KS'])
            return data,design(data)[0],optimize(data,ix,kind)[0],ix
        answer=train(z,0)
        for x,y in zip(answer,train(alt,1)):
            assert np.array_equal(x,y)
        param=(*answer[1],answer[2])
        chosen=physical[route['positions']]
        scores,_=predict(chosen,param)
        noisy=chosen.copy()
        noisy[1:]*=100
        assert predict(noisy,param)[0][0]==scores[0]==predict(chosen[:1],param)[0][0]
        back={order[j]:v for j,v in zip(route['positions'],scores)}
        pairs=[(i,i+1) for i in range(0,len(scores),2)]
        direct=[(8*i+j,8*i+j+1) for i in route['eval'] for j in range(0,8,2)]
        pair_gaps(np.array([back[j] for j in sorted(back)]),z,pairs,direct,param)
    group=dict(start=2,inverse=[2,0,1],order=[1,2,0])
    assert group_edges(group,[(0,1)])[0]==[(4,2)]
    reject(group_edges,group,[(0,0)])
    reject(group_edges,group,[(0,1),(0,1)])
    reject(match,np.array([0.]),np.array([1e-16]))
    stat=ledger([('x',1),('y',2)],[1.,-1.,0.],[1.,-1.,0.],'B',0)
    assert stat[3]['mean']==F(5,8)!=F(1,2) and average([stat[1]]*3+[[0,0]])==[F(3,4),F(3,16)]
    reject(ledger,[('x',1)],[1.],[1.],'B',1,{'x':[0]})
    with patch.object(common,'lock',lambda:None),patch.object(common,'read',lambda f:dict(files={'033/edges.jsonl':{},'035/questions.jsonl':{},'037/IF.json':{},'037/scored.json':{}})),patch.object(Path,'is_file',return_value=False):
        reject(common.source,'edges.jsonl')
        reject(common.source,'questions.jsonl','035')
        reject(common.source,'scored.json','037')
        reject(common.source,'IF.json','037')
        with patch.object(evaluate,'lock',lambda:None):
            reject(evaluate.run)
    with patch.object(common,'read',return_value={'files':{'fake':'invalid'}}),patch.object(common,'digest',return_value='other'):
        reject(common.verify,'fake')
    print('PASS projections, isolation, inverses, IF, literal P/J/L derivatives, symmetries, Newton, signs and locks')

if __name__=='__main__':
    rng=np.random.default_rng(38038)
    math_tests(rng)
    routing(rng)
