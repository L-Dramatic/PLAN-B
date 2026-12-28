"""Alternative residuals, signed gaps and selection. No primary optimizer import."""
import torch as t
import math

def scatter(data,order):
    out=[]
    for x in data:
        y=t.empty_like(x)
        y[order]=x
        out.append(y)
    return tuple(out)

def check(data,head,record):
    code,scales,w=head
    a,b,c=(x.reshape(-1,2,*x.shape[1:]).diff(dim=1).squeeze(1).neg() for x in data)
    computed=[float(x.norm())/math.sqrt(x.numel()) for x in (a,b,c)]
    assert all(math.isclose(x,y,rel_tol=1e-12) for x,y in zip(scales,computed))
    r,k,l=scales
    m=len(a)
    M=c.reshape(m,1)/l if code=='L' else b/k
    f=a/r
    u=t.ones(m)
    u[1::2]=-1
    reg=record['reg']
    delta=M.mv(w)
    if code in ('B','T'):
        margins=u*(delta if code=='T' else delta+f)
        losses=4*((-margins).clamp_min(0)+t.log1p(t.exp(-margins.abs())))
        deriv=4*u*(t.sigmoid(margins)-1)
        grad=deriv@M/m+reg*w
    else:
        common=f.view(-1,2).mean(1).repeat_interleave(2)
        target=-common if code in 'PL' else u-f if code=='Y' else -f
        losses=(delta-target).square()/2
        grad=((M.T@M)@w-M.T@target)/m+reg*w
        if code in 'PL':
            g=(delta+f).view(-1,2)
            tv=(f[::2]-f[1::2])/2
            alt=(g.mean(1).square()+((g[:,0]-g[:,1])/2-tv).square())/2
            assert t.allclose(alt,losses.view(-1,2).mean(1),rtol=1e-12,atol=1e-12)
    obj=float(losses.sum()/m+reg*w.square().sum()/2)
    norm=float(grad.abs().amax())
    assert norm<=1e-7 and abs(obj-record['objective'])<=1e-8
    return dict(check_objective=obj,check_gradient=norm)

def direct(data,head,i,j):
    s,h,d=data
    code,(r,k,l),w=head
    f=(s[i]-s[j])/r
    if code=='A':
        out=f
    elif code=='L':
        out=f+(d[i]-d[j])/l*w[0]
    else:
        y=((h[i]-h[j])/k)@w
        out=y if code=='T' else f+y
    return out.tolist()

def sign(x):
    return int(x>0)-int(x<0)

def compare(values,gaps,left,right,raw=None):
    errs=[]
    for ix,(a,b,g) in enumerate(zip(left,right,gaps,strict=True)):
        x=values[a]-values[b]
        assert math.isfinite(x) and math.isfinite(g)
        errs.append(abs(x-g))
        assert errs[-1]<=1e-8*(1+abs(g)) and sign(x)==sign(g),(ix,x,g)
        if raw is not None:
            assert sign(raw[a]-raw[b])==sign(x)
    return dict(n=len(gaps),max_error=max(errs),near=sum(abs(g)<=1e-6 for g in gaps),
                raw_near=sum(abs(raw[i]-raw[j])<=1e-6 for i,j in zip(left,right)) if raw is not None else '')

def validate(g):
    pairs=[(g[j],-g[j+1]) for j in range(len(g)-2,-1,-2)]
    return dict(double=sum(min(z)>0 for z in pairs),credit2=sum((x>=0)+(x>0) for z in pairs for x in z),
                ties=sum(x==0 for z in pairs for x in z))

def select(scores):
    keep=list(scores)
    for field in ['double','credit2','reg']:
        best=sorted(x[field] for x in keep)[-1]
        keep=[x for x in keep if x[field]==best]
    [row]=keep
    return row['reg']
