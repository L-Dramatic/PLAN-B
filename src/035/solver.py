"""Fixed NumPy FP64 residual BT. Each process receives only its training projection(s)."""
from common import *
import numpy as np
import math

def data(f,scale,kind):
    files=[]
    for label in ('KS' if scale=='shared' else kind):
        prefix=f'train{f}{label}'
        verify(prefix)
        files.append((label,loadarr(prefix+'.npy')))
    assert all(x.shape==(1536,1025) and x.dtype==np.float64 and np.isfinite(x).all() for _,x in files)
    return dict(files)

def rms(rows):
    z=np.concatenate(list(rows.values()))
    sc=[float(np.sqrt(np.mean(np.square(v)))) for v in (z[:,0],z[:,1:])]
    assert all(v>0 and math.isfinite(v) for v in sc)
    return sc

def evaluate(M,b,u,w):
    m=len(b)
    x=-u*(b+M@w)
    p=np.exp(-np.logaddexp(0.,-x))
    loss=4*np.mean(np.logaddexp(0.,x))+w.dot(w)/8
    grad=.25*w-(4/m)*(M.T@(u*p))
    assert np.isfinite(loss) and np.isfinite(grad).all() and np.isfinite(p).all()
    return float(loss),grad,p

def hessian(M,p):
    H=((4./len(p))*M.T)@(M*(p*(1.-p))[:,None])
    H.flat[::len(H)+1]+=.25
    assert np.isfinite(H).all()
    return H

def inf(v):
    return float(np.max(np.abs(v)))

def solve(H,g):
    L=np.linalg.cholesky(H)
    x=-g.copy()
    n=len(g)
    for i in range(n):
        x[i]=(x[i]-L[i,:i]@x[:i])/L[i,i]
    U=L.T.copy()
    for i in reversed(range(n)):
        x[i]=(x[i]-U[i,i+1:]@x[i+1:])/U[i,i]
    err=inf(H@x+g)
    assert np.isfinite(x).all() and err<=1e-9*(1+inf(g)) and g@x<0
    return x,err

def optimize(rows,kind,record=None):
    sc=rms(rows)
    r,k=sc
    X=rows[kind]
    M=np.ascontiguousarray(X[:,1:]/k)
    b=X[:,0]/r
    u=np.tile([1.,-1.],len(b)//2)
    w=np.zeros(M.shape[1],np.float64)
    peak=0.
    for i in range(61):
        obj,grad,p=evaluate(M,b,u,w)
        event=dict(step=i,objective=obj,gradient=inf(grad),norm=float(np.linalg.norm(w)))
        if inf(grad)<=1e-7:
            if record:
                record(dict(**event,stop='gradient'))
            return w,dict(scales=sc,updates=i,objective=obj,gradient=inf(grad),norm=event['norm'],max_residual=peak)
        assert i<60
        v,err=solve(hessian(M,p),grad)
        peak=max(err,peak)
        slope=float(v@grad)
        attempts=[]
        for j in range(31):
            a=2.**(-j)
            trial=w+a*v
            loss=evaluate(M,b,u,trial)[0]
            attempts.append(loss)
            if loss<=obj+1e-4*a*slope:
                w=trial
                break
        else:
            raise ArithmeticError('Armijo exhausted')
        if record:
            record(dict(**event,alpha=a,residual=err,slope=slope,attempts=attempts))

def train(f,scale,kind):
    lock()
    key=tag(f,scale,kind)
    rows=data(f,scale,kind)
    trace=key+'.trace'
    assert not (P/trace).exists() and not (P/(key+'.npy')).exists()
    def step(obj):
        guard()
        log(P/trace,**obj)
    start=time.perf_counter()
    w,result=optimize(rows,kind,step)
    seconds=time.perf_counter()-start
    savearr(key+'.npy',w)
    write(P/(key+'.json'),dict(fold=f,scale=scale,arm=kind,seconds=seconds,reg=.25,rows=1536,
         code=digest(Path(__file__)),weight_sha=digest(P/(key+'.npy')),**result))
    seal(key,[trace,key+'.npy',key+'.json'])

def independent(rows,kind,w,sc):
    # Assemble signed margins and derivatives anew. No use of the solver or its state.
    for pos,cols in enumerate([slice(0,1),slice(1,None)]):
        blocks=[x[:,cols] for x in rows.values()]
        value=math.sqrt(math.fsum(float(np.einsum('ij,ij->',v,v)) for v in blocks)/sum(v.size for v in blocks))
        assert math.isclose(value,sc[pos],rel_tol=1e-12,abs_tol=1e-12)
    r,k=sc
    X=rows[kind]
    signed=X.copy()
    signed[1::2]*=-1.
    losses=[]
    parts=[]
    for start in range(0,len(X),64):
        chunk=signed[start:start+64]
        Z=chunk[:,1:]/k
        g=chunk[:,0]/r+np.einsum('ij,j->i',Z,w)
        derivative=[]
        for z in g.tolist():
            v=math.exp(-abs(z))
            losses.append(math.log1p(v)+max(0.,-z))
            derivative.append(-4*(v if z>=0 else 1)/(1+v))
        parts.append(np.einsum('i,ij->j',np.array(derivative),Z))
    grad=np.array([math.fsum(v)/len(X)+theta/4 for v,theta in zip(zip(*parts),w,strict=True)])
    obj=4*math.fsum(losses)/len(X)+math.fsum(x*x for x in w.tolist())/8
    return obj,grad

def audit():
    lock()
    records=[]
    files=[]
    for job in slots():
        key=tag(*job)
        verify(key)
        record=read(P/(key+'.json'))
        weights=loadarr(key+'.npy')
        assert weights.shape==(1024,) and record['weight_sha']==digest(P/(key+'.npy'))
        sc=record.pop('scales')
        rows=data(*job)
        x=rows[job[2]]
        obj,grad=independent(rows,job[2],weights,sc)
        loss,other,_=evaluate(np.ascontiguousarray(x[:,1:]/sc[1]),x[:,0]/sc[0],np.tile([1.,-1.],768),weights)
        assert abs(loss-record['objective'])<=1e-8 and abs(inf(other)-record['gradient'])<=1e-8
        assert max(abs(obj-loss),abs(obj-record['objective']))<=1e-8 and inf(grad-other)<=1e-8
        assert max(inf(grad),inf(other),record['gradient'])<=1e-7
        records.append(dict(model=key,**record,r=sc[0],k=sc[1],check_loss=obj,check_grad=inf(grad),grad_gap=inf(grad-other)))
        files.extend([key+'.lock',key+'.json',key+'.npy',key+'.trace'])
    for i in range(0,16,4):
        assert all(records[i][k]==records[i+1][k] for k in ['r','k'])
    csvout(P/'fit.csv',records)
    seal('fits',files+['fit.csv','design.lock'])
