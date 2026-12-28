"""CPU FP64 optimization and a one-candidate prediction interface."""
import torch as t
import time,math
from common import P,log

HEADS='APBTYZL'
GRID=(1/64,1/4,4,64)

def scale(data):
    s,h,l=data
    d=s[::2]-s[1::2]
    D=h[::2]-h[1::2]
    q=l[::2]-l[1::2]
    scales=[float(x.square().mean().sqrt()) for x in (d,D,q)]
    assert all(math.isfinite(a) and a>0 for a in scales)
    r,k,b=scales
    f=d/r
    u=t.tensor([1.,-1.]).repeat(len(d)//2)
    target=u*((f[::2]-f[1::2])/2).repeat_interleave(2)
    return dict(scales=scales,z=D/k,v=q[:,None]/b,f=f,u=u,target=target)

def one(s,h,length,head):
    code,scales,theta=head
    r,k,l=scales
    if code=='A':
        return s/r
    if code=='L':
        return s/r+float(theta[0])*length/l
    val=float(t.dot(theta,h))/k
    return val if code=='T' else s/r+val

def predict(data,head):
    start=time.perf_counter()
    s,h,l=data
    values=[one(x,w,y,head) for x,w,y in zip(s.tolist(),h.unbind(),l.tolist(),strict=True)]
    assert all(map(math.isfinite,values))
    return values,time.perf_counter()-start

def logistic(M,b,u,w,reg):
    g=b+M@w
    prob=t.sigmoid(-u*g)
    obj=4*t.logaddexp(t.zeros_like(g),-u*g).mean()+reg*w.dot(w)/2
    grad=reg*w-(4/len(u))*(M.T@(u*prob))
    return obj,grad,prob

def hessian(M,prob,reg):
    H=(4/len(prob))*M.T@(M*(prob*(1-prob))[:,None])
    H.diagonal().add_(reg)
    return H

def solve(H,rhs):
    return t.cholesky_solve(rhs[:,None],t.linalg.cholesky(H)).flatten()

def optimize(code,reg,data,trace=None):
    begin=time.perf_counter()
    assert code in HEADS[1:] and reg in GRID
    M=data['v' if code=='L' else 'z']
    f,u=data['f'],data['u']
    b=t.zeros_like(f) if code=='T' else f
    m,p=M.shape
    w=t.zeros(p)
    hist=[]
    def note(i,obj,grad,step,reason):
        assert t.isfinite(obj) and t.isfinite(grad).all()
        state=dict(update=i,objective=float(obj),gradient=float(grad.abs().max()),step=step,reason=reason)
        hist.append(state)
        if trace:
            log(P/'optimization.jsonl',fit=trace,**state)
    if code not in 'BT':
        y=data['target'] if code in 'PL' else u if code=='Y' else t.zeros_like(f)
        for i in range(2):
            v=b+M@w-y
            note(i,(v@v/m+reg*(w@w))/2,M.T@v/m+reg*w,i,'normal_equation' if i else 'zero')
            if not i:
                H=M.T@M/m
                H.diagonal().add_(reg)
                w=solve(H,M.T@(y-b)/m)
    else:
        step=0
        for i in range(61):
            loss,grad,prob=logistic(M,b,u,w,reg)
            done=grad.abs().max().item()<=1e-7
            note(i,loss,grad,step,'gradient' if done else 'Newton')
            if done:
                break
            assert i<60
            direction=solve(hessian(M,prob,reg),-grad)
            slope=grad.dot(direction)
            assert slope<0
            for j in range(31):
                step=2.**(-j)
                candidate=w+step*direction
                new=logistic(M,b,u,candidate,reg)[0]
                assert t.isfinite(new)
                if new<=loss+1e-4*step*slope:
                    w=candidate
                    break
            else:
                raise ArithmeticError('Armijo')
    assert hist[-1]['gradient']<=1e-7 and t.isfinite(w).all()
    record=dict(head=code,reg=reg,m=m,dim=p,norm=float(w.norm()),objective=hist[-1]['objective'],
        gradient=hist[-1]['gradient'],updates=len(hist)-1,stop=hist[-1]['reason'],seconds=time.perf_counter()-begin)
    return (code,data['scales'],w),record

def rank(values):
    dx=[x-y for x,y in zip(values[::2],values[1::2])]
    return dict(double=sum(a>0>b for a,b in zip(dx[::2],dx[1::2])),
                credit2=sum(1+(x>0)-(x<0) for i,d in enumerate(dx) for x in [d if i%2==0 else -d]),
                ties=dx.count(0))

def choose(rows):
    return max(rows,key=lambda x:(x['double'],x['credit2'],x['reg']))['reg']
