"""Toy vectors only. No cache, model or scoring labels."""
from pathlib import Path
import sys,random,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src/037'))
from unittest.mock import patch
import numpy as np
from solver import tilted,independent,design,optimize,solve
from prepare import plan,projection,restore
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

def loop(w,data,arm):
    a,b,X,Y=data
    n=len(a)
    z=0.
    g=np.zeros_like(w)
    H=np.zeros((len(w),len(w)))
    denom=0
    for i in range(n):
        for j in range(n):
            if arm!='all' and (arm=='M')!=(i==j):
                continue
            u,v=X[i],Y[j]
            p,q=np.exp([-a[i]-u@w,-b[j]-v@w])
            d=2+p+q
            z+=4*np.log(d/2)
            m=(p*u+q*v)/d
            g-=4*m
            H+=4*((p*np.outer(u,u)+q*np.outer(v,v))/d-np.outer(m,m))
            denom+=1
    return z/denom+w@w/8,g/denom+w/4,H/denom+np.eye(len(w))/4

def math_tests(rng):
    for n in [2,3,7]:
        Z=rng.normal(size=(2*n,5))
        w=rng.normal(size=4)
        sc,D=design(Z)
        a,b,X,Y=D
        ix=rng.permutation(n)
        for arm in 'MX':
            L,g,H=tilted(w,*D,arm)
            assert min(np.linalg.eigvalsh(H))>=.25-1e-12
            check=independent(Z,arm,w,sc)
            close(L,check[0])
            close(g,check[1])
            assert check[2]==(n if arm=='M' else n*(n-1))
            for ref in (loop(w,D,arm),tilted(w,b,a,Y,X,arm),tilted(w,*(x[ix] for x in D),arm)):
                for i,v in enumerate([L,g,H]):
                    close(v,ref[i])
            h=1.e-5
            e=rng.normal(size=4)
            p=tilted(w+h*e,*D,arm)
            m=tilted(w-h*e,*D,arm)
            close((p[0]-m[0])/(2*h),g@e,1e-6)
            close((p[1]-m[1])/(2*h),H@e,1e-6)
            v,err=solve(H,g)
            close(v,np.linalg.solve(H,-g))
            # Contributions of X's excluded diagonal, including curvature, are absent.
            for j in range(3):
                close(n*n*loop(w,D,'all')[j],n*tilted(w,*D,'M')[j]+n*(n-1)*tilted(w,*D,'X')[j])
            for one,two in zip(tilted(w,a,b*0,X,Y*0,'M'),tilted(w,a,b*0,X,Y*0,'X')):
                close(one,two)
            for x in tilted(w,np.full(n,10000.),np.full(n,-10000.),X,Y,arm):
                assert np.isfinite(x).all()
            trace=[]
            W,out=optimize(Z,arm,trace.append)
            assert out['gradient']<=1e-7 and len(trace)==out['updates']+1
            for event in trace[:-1]:
                for j,loss in enumerate(event['attempts']):
                    assert (loss<=event['objective']+1e-4*2**(-j)*event['slope'])==(j==len(event['attempts'])-1)
            close(tilted(np.zeros(4),a,a,X,X,'M')[0],4*np.mean(np.logaddexp(0.,-a)))
    reject(design,np.zeros((4,5)))
    reject(design,np.full((4,5),np.nan))

def routing(rng):
    keys=[dict(key=str(i),answer_pair=[str(i)],hashes={k:str(i) for k in
          ['criteria_x','criteria_y','response_a','response_b','scenario_x','scenario_y']}) for i in range(12)]
    order=list(range(96))
    random.Random(37037).shuffle(order)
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
    alt.reshape(12,8,-1)[:,:4]=999
    alt.reshape(12,8,-1)[route['eval']]=-999
    for kind in 'MX':
        def train(x,unused_old):
            data=projection(x,route['train'],'S')
            return data,design(data)[0],optimize(data,kind)[0]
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
    with patch.object(common,'lock',lambda:None),patch.object(common,'read',lambda f:dict(files={'033/edges.jsonl':{},'035/questions.jsonl':{}})),patch.object(Path,'is_file',return_value=False):
        reject(common.source,'edges.jsonl')
        reject(common.source,'questions.jsonl','035')
        with patch.object(evaluate,'lock',lambda:None):
            reject(evaluate.run)
    with patch.object(common,'read',return_value={'files':{'fake':'invalid'}}),patch.object(common,'digest',return_value='other'):
        reject(common.verify,'fake')
    print('PASS projections, isolation, inverses, IF, literal M/X derivatives, symmetries, Newton, signs and locks')

if __name__=='__main__':
    rng=np.random.default_rng(37037)
    math_tests(rng)
    routing(rng)
