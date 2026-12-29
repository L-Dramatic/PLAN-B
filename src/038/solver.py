"""038 fixed alignment objective. Newton controls adapted from 035, objective from TASK section 4."""
from common import *
import numpy as np
import math

def data(f):
    verify(f'train{f}')
    z=loadarr(f'train{f}.npy')
    assert z.shape==(3072,1025) and z.dtype==np.float64 and np.isfinite(z).all()
    return z,loadarr(f'blocks{f}.npy')

def design(z):
    assert len(z)%4==0 and np.isfinite(z).all() and z.dtype==np.float64
    r,k=[float(np.sqrt(np.mean(v*v))) for v in (z[:,0],z[:,1:])]
    assert min(r,k)>0 and np.isfinite([r,k]).all()
    U=z.copy()
    U[:,0]/=r
    U[:,1:]/=k
    U[1::2]*=-1
    return (r,k),U

# UK, US contain signed [d/r, D/k], rows (x0,y0,x1,y1,...).
# blocks is a partition of the training question indices into groups of 16.
def penalty(UK, US, blocks, arm):
    m,p = UK.shape
    assert US.shape == UK.shape and m % 2 == 0 and arm in ("P","J","L")
    if arm == "P":
        return np.zeros((p,p), dtype=np.float64)
    if arm == "J":
        V = UK-US
        return (V.T @ V) / m
    ix = np.asarray(blocks, dtype=int)
    h = ix.shape[1]
    assert h > 1 and np.array_equal(np.sort(ix.ravel()), np.arange(m//2))
    # Same direction only. C is the average cross product E[UK_i US_j^T], j!=i.
    rows = (2*ix[:,None,:]+np.arange(2)[None,:,None]).reshape(-1,h)
    A, B = UK[rows].sum(axis=1), US[rows].sum(axis=1)
    C = (A.T @ B - UK.T @ US) / (m*(h-1))
    Q = (UK.T @ UK + US.T @ US)/m - C - C.T
    return (Q+Q.T)*0.5

def objective(w, U, Q, hessian=True):
    # U = vstack((UK,US)), Q = penalty(UK,US,blocks,arm)
    v = np.r_[1., w]
    Z = U[:,1:]
    a = -(U @ v)
    qv = Q @ v
    loss = 4*np.logaddexp(0.,a).mean() + (w @ w)/8 + (v @ qv)/8
    s = np.exp(-np.logaddexp(0.,-a))
    g = .25*(w+qv[1:]) - (4./len(U))*(Z.T @ s)
    assert np.isfinite(loss) and np.isfinite(g).all()
    if not hessian:
        return loss,g,None
    H = (4./len(U))*(Z.T @ ((s*(1.-s))[:,None]*Z)) + .25*Q[1:,1:]
    H = (H+H.T)*.5
    H.flat[::len(w)+1] += .25
    assert np.isfinite(H).all()
    return loss,g,H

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

def optimize(z,blocks,arm,record=None):
    t,c=time.perf_counter(),time.process_time()
    sc,U=design(z)
    Q=penalty(*np.split(U,2),blocks,arm)
    w=np.zeros(z.shape[1]-1,np.float64)
    peak=0.
    for i in range(61):
        obj,grad,H=objective(w,U,Q)
        event=dict(step=i,objective=float(obj),gradient=inf(grad),norm=float(np.linalg.norm(w)))
        v=np.r_[1.,w]
        event.update(bt=float(4*np.logaddexp(0.,-(U@v)).mean()),ridge=float(w@w/8),alignment=float(v@Q@v/8),
                     cpu=time.process_time()-c,wall=time.perf_counter()-t)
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
            loss=objective(trial,U,Q,False)[0]
            attempts.append(float(loss))
            if loss<=obj+1e-4*a*slope:
                w=trial
                break
        else:
            raise ArithmeticError('Armijo exhausted')
        if record:
            record(dict(**event,halvings=j,alpha=a,residual=err,slope=slope,attempts=attempts))

def train(f,arm):
    lock()
    key=tag(f,arm)
    z,blocks=data(f)
    trace=key+'.trace'
    assert not (P/trace).exists() and not (P/(key+'.npy')).exists()
    def step(obj):
        guard()
        log(P/trace,**obj)
    start=time.perf_counter()
    w,result=optimize(z,blocks,arm,step)
    seconds=time.perf_counter()-start
    savearr(key+'.npy',w)
    write(P/(key+'.json'),dict(fold=f,arm=arm,seconds=seconds,reg=.25,rows=3072,
        code=digest(Path(__file__)),weight_sha=digest(P/(key+'.npy')),**result))
    seal(key,[trace,key+'.npy',key+'.json',f'train{f}.lock'])

def independent(z,blocks,arm,w,sc):
    # Explicit (K_i, S_j) pairs, one local block and one direction at a time.
    r,k=[math.sqrt(math.fsum(np.einsum('ij,ij->i',v,v))/v.size) for v in (z[:,:1],z[:,1:])]
    for x,y in zip([r,k],sc):
        assert math.isclose(x,y,rel_tol=1e-12,abs_tol=1e-12)
    X=z[:,1:]/sc[1]
    X[1::2]*=-1
    b=z[:,0]/sc[0]
    b[1::2]*=-1
    m=b+np.einsum('ij,j->i',X,w)
    p=np.exp(-abs(m))
    factors=np.where(m<0,1.,p)/(1+p)
    logistic=math.fsum(max(-a,0.)+math.log1p(t) for a,t in zip(m,p))*4/len(m)
    parts=[np.einsum('i,ij->j',factors[i:i+64],X[i:i+64]) for i in range(0,len(z),64)]
    grad=w/4-4*np.array(list(map(math.fsum,zip(*parts))))/len(m)
    loss=logistic+math.fsum(t*t for t in w.tolist())/8
    if arm=='P':
        return loss,grad,0
    h=len(z)//2
    visits=np.zeros(2*h,dtype=int)
    sq=[]
    vectors=[]
    assert sorted(blocks.ravel())==list(range(h//2))
    for block in blocks:
        for d in (0,1):
            pairs=[(2*i+d,h+2*j+d) for i in block for j in block if (i==j)==(arm=='J')]
            assert len(set(pairs))==len(pairs)
            a,b=np.array(pairs).T
            assert np.all(a%2==b%2) and np.all((a==b-h)==(arm=='J'))
            np.add.at(visits,a,1)
            np.add.at(visits,b,1)
            e=m[a]-m[b]
            sq.extend((e*e).tolist())
            vectors.append(np.einsum('i,ij->j',e,X[a]-X[b]))
    count=len(sq)
    mult=1 if arm=='J' else blocks.shape[1]-1
    assert count==h*mult and np.all(visits==mult)
    reg=math.fsum(sq)/count
    if arm=='J':
        x,y=(m[:h]-m[h:]).reshape(-1,2).T
        assert math.isclose(reg,math.fsum(((x-y)/2)**2+((x+y)/2)**2)/(h//2),rel_tol=1e-12,abs_tol=1e-12)
    return loss+reg/8,grad+np.array(list(map(math.fsum,zip(*vectors))))/(4*count),count

def audit():
    lock()
    verify('design')
    records=[]
    files=[]
    for f,arm in slots():
        key=tag(f,arm)
        verify(key)
        meta=read(P/(key+'.json'))
        w=loadarr(key+'.npy')
        assert w.shape==(1024,) and meta['weight_sha']==digest(P/(key+'.npy'))
        sc=meta.pop('scales')
        z,blocks=data(f)
        t=time.perf_counter()
        check=loadarr(f'check{f}.npy')
        assert np.array_equal(check,z)
        obj,grad,count=independent(check,blocks,arm,w,sc)
        U=design(z)[1]
        loss,other,_=objective(w,U,penalty(*np.split(U,2),blocks,arm),False)
        assert abs(loss-meta['objective'])<=1e-8 and abs(inf(other)-meta['gradient'])<=1e-8
        assert max(abs(obj-loss),abs(obj-meta['objective']))<=1e-8 and inf(grad-other)<=1e-8
        assert max(inf(grad),inf(other),meta['gradient'])<=1e-7
        assert count==dict(P=0,J=1536,L=23040)[arm]
        records.append(dict(model=key,**meta,pairs=count,r=sc[0],k=sc[1],check_loss=obj,check_grad=inf(grad),
                            grad_gap=inf(grad-other),audit_seconds=time.perf_counter()-t))
        files.extend([key+'.lock',key+'.json',key+'.npy',key+'.trace'])
    for i in range(0,12,3):
        assert all(records[i][k]==records[i+1][k]==records[i+2][k] for k in ['r','k'])
    csvout(P/'fit.csv',records)
    seal('fits',files+['fit.csv','design.lock'])
    with (HIST/'fit.csv').open(encoding='utf8') as src:
        ref={x['model']:x for x in csv.DictReader(src)}
    for row in records:
        for a in 'KS':
            base=ref[str(row['fold'])+'_shared_'+a]
            assert all(math.isclose(row[k],float(base[k]),rel_tol=1e-12,abs_tol=1e-12) for k in ['r','k'])
    seal('scales',['fits.lock','fit.csv'])
