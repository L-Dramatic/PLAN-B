"""037 fixed grouped objective. Newton controls adapted from 035, objective from TASK section 4."""
from common import *
import numpy as np
import math

def data(f):
    verify(f'train{f}')
    z=loadarr(f'train{f}.npy')
    assert z.shape==(1536,1025) and z.dtype==np.float64 and np.isfinite(z).all()
    return z

def design(z):
    assert len(z)%2==0 and np.isfinite(z).all()
    r,k=[float(np.sqrt(np.mean(v*v))) for v in (z[:,0],z[:,1:])]
    assert min(r,k)>0 and np.isfinite([r,k]).all()
    return (r,k),(z[::2,0]/r,-z[1::2,0]/r,z[::2,1:]/k,-z[1::2,1:]/k)

def tilted(w, bx, by, X, Y, arm, need_hessian=True):
    # bx, by and rows of X, Y are already signed. No further sign change.
    # M = paired, X = all off-diagonal. X argument is a design matrix.
    n = len(bx)
    assert arm in ("M", "X") and n > 1 and X.shape == Y.shape
    a, b = -(bx + X @ w), -(by + Y @ w)
    if arm == "M":
        u, v, den = a, b, n
    else:
        u, v, den = a[:, None], b[None, :], n*(n-1)
    lz = np.logaddexp(np.log(2.), np.logaddexp(u, v))
    p, q = np.exp(u-lz), np.exp(v-lz)
    L = lz - np.log(2.)
    if arm == "X":
        for arr in (L, p, q):
            np.fill_diagonal(arr, 0.)
    k = 4./den
    val = k*L.sum() + (w @ w)/8.
    if arm == "M":
        left, right = p, q
    else:
        left, right = p.sum(axis=1), q.sum(axis=0)
    grad = .25*w - k*(X.T @ left + Y.T @ right)
    assert np.isfinite(val) and np.isfinite(grad).all()
    if not need_hessian:
        return val, grad, None
    h, j, t = p*(1-p), q*(1-q), p*q
    if arm == "X":
        h, j = h.sum(axis=1), j.sum(axis=0)
        cross = X.T @ (t @ Y)
    else:
        cross = X.T @ (t[:, None]*Y)
    H = k*(X.T @ (h[:, None]*X) + Y.T @ (j[:, None]*Y) - cross - cross.T)
    H = (H + H.T)*.5
    H.flat[::len(w)+1] += .25
    assert np.isfinite(H).all()
    return val, grad, H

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

def optimize(z,arm,record=None):
    sc,inputs=design(z)
    w=np.zeros(z.shape[1]-1,np.float64)
    peak=0.
    for i in range(61):
        obj,grad,H=tilted(w,*inputs,arm)
        event=dict(step=i,objective=float(obj),gradient=inf(grad),norm=float(np.linalg.norm(w)))
        if record:
            event['weights']=w.tolist()
            event['grad_vector']=grad.tolist()
        if i==0:
            initial=event['objective']
        if inf(grad)<=1e-7:
            if record:
                record(dict(**event,stop='gradient'))
            return w,dict(scales=sc,updates=i,initial=initial,objective=float(obj),gradient=inf(grad),norm=event['norm'],max_residual=peak)
        assert i<60
        v,err=solve(H,grad)
        peak=max(err,peak)
        slope=float(v@grad)
        attempts=[]
        for j in range(31):
            a=2.**(-j)
            trial=w+a*v
            loss=tilted(trial,*inputs,arm,False)[0]
            attempts.append(float(loss))
            if loss<=obj+1e-4*a*slope:
                w=trial
                break
        else:
            raise ArithmeticError('Armijo exhausted')
        if record:
            record(dict(**event,alpha=a,residual=err,slope=slope,attempts=attempts))

def train(f,arm):
    lock()
    key=tag(f,arm)
    z=data(f)
    trace=key+'.trace'
    assert not (P/trace).exists() and not (P/(key+'.npy')).exists()
    def step(obj):
        guard()
        log(P/trace,**obj)
    start=time.perf_counter()
    w,result=optimize(z,arm,step)
    seconds=time.perf_counter()-start
    savearr(key+'.npy',w)
    write(P/(key+'.json'),dict(fold=f,arm=arm,seconds=seconds,reg=.25,rows=1536,
        code=digest(Path(__file__)),weight_sha=digest(P/(key+'.npy')),**result))
    seal(key,[trace,key+'.npy',key+'.json',f'train{f}.lock'])

def independent(z,arm,w,sc):
    # Independent scale, signed margins and max-shifted row reductions.
    r,k=[math.sqrt(math.fsum(np.einsum('ij,ij->i',v,v).tolist())/v.size) for v in (z[:,:1],z[:,1:])]
    for x,y in zip([r,k],sc):
        assert math.isclose(x,y,rel_tol=1e-12,abs_tol=1e-12)
    # Compare gradients in exactly the same coordinate system.
    signed=z.copy()
    signed[1::2]*=-1.
    F=signed[:,1:]/sc[1]
    vals=-(signed[:,0]/sc[0]+np.einsum('ij,j->i',F,w))
    n=len(z)//2
    b=vals[1::2]
    ln2=math.log(2)
    left=np.zeros(n)
    right=np.zeros(n)
    visits=np.zeros(n,dtype=int)
    sums=[]
    for i,a in enumerate(vals[::2]):
        ids=np.array([i]) if arm=='M' else np.concatenate([np.arange(i),np.arange(i+1,n)])
        visits[ids]+=1
        v=b[ids]
        u=np.maximum(max(a,ln2),v)
        l=np.exp(a-u)
        h=np.exp(v-u)
        normal=np.exp(ln2-u)+l+h
        losses=(u-ln2)+np.log(normal)
        if arm=='M':
            lx,ly=np.logaddexp(0.,[a,b[i]])
            half=(lx-ly)*.5
            penalty=4*(np.logaddexp(half,-half)-ln2)
            C=(b[i]-a)/2
            t=-(a+b[i])/2
            alt=4*np.logaddexp(0.,-t+np.logaddexp(C,-C)-ln2)
            assert penalty>=-1e-12 and np.allclose(4*losses[0],[2*(lx+ly)+penalty,alt],rtol=1e-12,atol=1e-12)
        sums.append(math.fsum(losses))
        left[i]=math.fsum(l/normal)
        right[ids]+=h/normal
    count=1 if arm=='M' else n-1
    assert np.all(visits==count)
    norm=4/(n*count)
    weights=np.column_stack((left,right)).reshape(-1)
    parts=[np.einsum('i,ij->j',weights[i:i+64],F[i:i+64]) for i in range(0,2*n,64)]
    grad=np.array([theta/4-norm*math.fsum(col) for theta,col in zip(w,zip(*parts),strict=True)])
    loss=norm*math.fsum(sums)+math.fsum(x*x for x in w.tolist())/8
    return loss,grad,n*count

def audit():
    lock()
    records=[]
    files=[]
    for f,arm in slots():
        key=tag(f,arm)
        verify(key)
        meta=read(P/(key+'.json'))
        w=loadarr(key+'.npy')
        assert w.shape==(1024,) and meta['weight_sha']==digest(P/(key+'.npy'))
        sc=meta.pop('scales')
        z=data(f)
        t=time.perf_counter()
        obj,grad,count=independent(z,arm,w,sc)
        loss,other,_=tilted(w,*design(z)[1],arm,False)
        assert abs(loss-meta['objective'])<=1e-8 and abs(inf(other)-meta['gradient'])<=1e-8
        assert max(abs(obj-loss),abs(obj-meta['objective']))<=1e-8 and inf(grad-other)<=1e-8
        assert max(inf(grad),inf(other),meta['gradient'])<=1e-7
        assert count==(768 if arm=='M' else 589056)
        records.append(dict(model=key,**meta,pairs=count,r=sc[0],k=sc[1],check_loss=obj,check_grad=inf(grad),
                            grad_gap=inf(grad-other),audit_seconds=time.perf_counter()-t))
        files.extend([key+'.lock',key+'.json',key+'.npy',key+'.trace'])
    for i in range(0,8,2):
        assert all(records[i][k]==records[i+1][k] for k in ['r','k'])
    csvout(P/'fit.csv',records)
    seal('fits',files+['fit.csv','design.lock'])
    with (HIST/'fit.csv').open(encoding='utf8') as src:
        ref={x['model']:x for x in csv.DictReader(src)}
    for row in records:
        base=ref[str(row['fold'])+'_native_S']
        assert all(math.isclose(row[k],float(base[k]),rel_tol=1e-12,abs_tol=1e-12) for k in ['r','k'])
    seal('scales',['fits.lock','fit.csv'])
