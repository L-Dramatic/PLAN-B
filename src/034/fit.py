"""CPU FP64 BT fits and sampling diagnostics. No evaluation feeds."""
import torch as t
from common import *
from design import *
REG=.25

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


def optimality(M,b,u,w):
    # Separately differentiate the log-sum-exp form. No optimizer state.
    var=w.detach().clone().requires_grad_(True)
    score=(M*var).sum(1)+b
    L=4*t.logsumexp(t.stack([score*0,-u*score]),dim=0).mean()+var.square().sum()/8
    grad,=t.autograd.grad(L,var)
    return L.item(),grad

def fit(M,b,u,key=None):
    start=time.perf_counter()
    w=t.zeros(M.shape[1])
    step=0
    for i in range(61):
        obj,grad,prob=logistic(M,b,u,w,REG)
        assert t.isfinite(obj) and t.isfinite(grad).all()
        norm=grad.abs().max().item()
        if key:
            log(P/'trace.jsonl',model=key,iteration=i,loss=obj.item(),gradient=norm,step=step)
        if norm<=1e-7:
            break
        assert i<60
        d=solve(hessian(M,prob,REG),-grad)
        slope=grad@d
        assert slope<0
        for j in range(31):
            step=2.**(-j)
            v=w+step*d
            after=logistic(M,b,u,v,REG)[0]
            assert t.isfinite(after)
            if after<=obj+1e-4*step*slope:
                w=v
                break
        else:
            raise ArithmeticError('Armijo failure')
    seconds=time.perf_counter()-start
    check,other=optimality(M,b,u,w)
    assert abs(check-obj.item())<=1e-8 and other.abs().max()<=1e-7
    assert t.isfinite(w).all()
    return w,dict(reg=REG,norm=w.norm().item(),objective=obj.item(),gradient=norm,
       independent_loss=check,independent_gradient=other.abs().max().item(),
       gradient_discrepancy=(grad-other).abs().max().item(),updates=i,step=step,stop='gradient',seconds=seconds)

def noise(M,b,u):
    a=(-4*u*t.sigmoid(-u*b))[:,None]*M
    x,y,j,l=a.reshape(-1,4,a.shape[1]).unbind(1)
    vectors={'D':(x+y-j-l)/4,'U':(x+l-y-j)/4}
    n=len(x)
    values={k:v.square().sum(1) for k,v in vectors.items()}
    D,U=values.values()
    d,v=float(D.sum())/n**2,float(U.sum())/n**2
    row=dict(V_D=d,V_U=v,ratio=d/v if v else 'NA',smaller=int((D<U).sum()),equal=int((D==U).sum()),larger=int((D>U).sum()))
    return a,vectors,values,row

def diagnostics(M,b,u,head,plans):
    a,v,vals,row=noise(M,b,u)
    if head=='T':
        ix,iy,jx,jy=M.reshape(-1,4,M.shape[1]).unbind(1)
        for key,alt in [('D',(iy-ix)/2+(jx-jy)/2),('U',(jx+jy)/2-(ix+iy)/2)]:
            assert t.allclose(v[key],alt,rtol=1e-9,atol=1e-9)
    n=len(M)//4
    write(P/('groups_'+head+'.json'),{k:x.tolist() for k,x in vals.items()})
    rows=[]
    for rep,layout in enumerate(plans):
        for k in 'DU':
            deltas=[]
            for h in range(2):
                ids=layout[k+str(h)]
                direct=a[ids].mean(0)-a.mean(0)
                signs=t.tensor([1.-2*(bit(rep,g,k)^h) for g in range(n)])
                alt=signs@v[k]/n
                x=float(direct@direct)
                y=float(alt@alt)
                assert abs(x-y)<=1e-9*(1+abs(y)) and t.allclose(direct,alt,rtol=1e-9,atol=1e-9)
                deltas.append(direct)
                rows.append(dict(head=head,b=rep,arm=k,half=h,squared=x,check=y,**row))
            err=float((deltas[0]+deltas[1]).abs().max())
            assert err<=1e-9
            for r in rows[-2:]:
                r['complement_error']=err
    return rows

def run():
    lock()
    verify('design')
    plans=read(P/'plans.json')
    assert plans==[plan(i) for i in range(16)]
    X=t.frombuffer(bytearray((P/'train.bin').read_bytes()),dtype=t.float64).reshape(2048,1025)
    u=t.tensor([1.,-1.]).repeat(1024)
    M=X[:,1:].contiguous()
    base={'B':X[:,0].contiguous(),'T':t.zeros(2048)}
    alloc={(int(x['b']),int(x['half']),x['arm']):x for x in csv.DictReader((P/'allocation.csv').read_text().splitlines())}
    records=[]
    paths=[]
    for rep,h,k,head in jobs():
        guard()
        key=name(rep,h,k,head)
        ids=plans[rep][k+str(h)]
        assert len(ids)==1024
        row=alloc[rep,h,k]
        path=key+'.json'
        assert not (P/path).exists()
        w,rec=fit(M[ids],base[head][ids],u[ids],key)
        write(P/path,w.tolist())
        paths.append(path)
        records.append(dict(model=key,head=head,b=rep,half=h,arm=k,rows=len(ids),questions=row['questions'],
                tokens=row['tokens'],**rec,weight_sha=digest(P/path)))
        log(P/'completed.jsonl',**records[-1])
        if len(records)%8==0:
            print('fits',len(records),'elapsed',elapsed(),flush=True)
    assert len(records)==len(set(paths))==128
    csvout(P/'fit.csv',records)
    csvout(P/'gradient.csv',[x for head in 'BT' for x in diagnostics(M,base[head],u,head,plans)])
    seal('fits',paths+['fit.csv','gradient.csv','groups_B.json','groups_T.json','design.lock','trace.jsonl','completed.jsonl'])

if __name__=='__main__':
    cpu()
    meter('fit',run)
