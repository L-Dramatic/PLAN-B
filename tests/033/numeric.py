"""CPU-only fictitious feature and optimization tests."""
import sys,inspect
sys.path.insert(0,'src/033')
from heads import *
from common import cpu,meter
import fitcheck as b

def run():
    data=(t.randn(40),t.randn(40,9),t.arange(40,dtype=t.float64))
    s,h,l=data
    z=scale(data)
    idx=t.arange(40).reshape(-1,4).flip(1).reshape(-1)
    swap=scale(tuple(x[idx] for x in data))
    for raw in [t.zeros_like(s),s*t.nan]:
        try:
            scale((raw,h,l))
        except AssertionError:
            pass
        else:
            raise AssertionError()
    for c in HEADS:
        w=t.zeros(1 if c=='L' else 1024)
        ok=(c,[1.,1.,1.],w)
        assert one(0.,t.zeros(1024),0,ok)==0
        try:
            one(0.,t.zeros(1024),0,ok,direction=1,key='id')
        except TypeError:
            pass
        else:
            raise AssertionError()
        if c=='A':
            continue
        head,log=optimize(c,.25,z)
        b.check(data,head,log)
        w=head[-1]
        assert w.numel()==(1 if c=='L' else 9)
        assert t.allclose(w,optimize(c,.25,swap)[0][-1],atol=1e-10)
        vals,_=predict(data,head)
        assert vals[0]==predict(tuple(x[:1] for x in data),head)[0][0]
        gaps=b.direct(data,head,list(range(0,40,2)),list(range(1,40,2)))
        assert rank(vals)==b.validate(gaps)
        M=z['v'] if c=='L' else z['z']
        u=z['u']
        base=z['f'] if c!='T' else t.zeros_like(u)
        if c in 'BT':
            r=t.randn(9)/5
            d=t.randn(9)
            obj,grad,p=logistic(M,base,u,r,.25)
            eps=1e-5
            a,g,_=logistic(M,base,u,r+eps*d,.25)
            v,q,_=logistic(M,base,u,r-eps*d,.25)
            assert abs((a-v)/(2*eps)-grad@d)<1e-7
            assert ((g-q)/(2*eps)-hessian(M,p,.25)@d).abs().max()<1e-7
        else:
            y=z['target'] if c in 'PL' else u if c=='Y' else t.zeros_like(u)
            direct=t.linalg.solve(M.T@M+5*t.eye(w.numel()),M.T@(y-base))
            assert (w-direct).abs().max()<1e-10
            assert (M.T@(M@w+base-y)/20+.25*w).abs().max()<1e-10
    assert b.select([dict(double=4,credit2=9,reg=k) for k in GRID])==64
    print('PASS dimensions isolation interchange gradients Hessians ridge optimality')

with t.no_grad():
    cpu()
    meter('synthetic_cpu',run)
