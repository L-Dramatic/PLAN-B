"""Fictitious CPU features only."""
import sys
sys.path.insert(0,'src/034')
from fit import *
from blind import predict,single
from cache import restore
from evaluate import score_if
from unittest.mock import patch

def run():
    m=dict(order=[2,0,1],inverse=[1,2,0])
    a=t.tensor([4.,1.,2.])
    assert restore(a,m)[0].tolist()==[1,2,4]
    M=t.randn(12,7)
    u=t.tensor([1.,-1.]).repeat(6)
    for code in 'BT':
        b=t.zeros(12) if code=='T' else t.randn(12)
        w=t.randn(7)
        d=t.randn(7)
        eps=1e-5
        obj,grad,p=logistic(M,b,u,w,.25)
        f,g,_=logistic(M,b,u,w+eps*d,.25)
        r,s,_=logistic(M,b,u,w-eps*d,.25)
        assert abs((f-r)/(2*eps)-grad@d)<1e-7
        assert ((g-s)/(2*eps)-hessian(M,p,.25)@d).abs().max()<1e-7
        v,info=fit(M,b,u)
        head=(code,v,(2.,3.))
        assert predict(b,M,head)[0][0]==predict(b[:1],M[:1],head)[0][0]
        try:
            single(0.,M[0],head,direction=1)
        except TypeError:
            pass
        else:
            raise AssertionError()
        data,vec,norm,row=noise(M,b,u)
        for k in 'DU':
            total=0
            for flags in product(range(2),repeat=3):
                ids=[4*g+r for g,flag in enumerate(flags) for r in
                     ({'D':[(0,1),(2,3)],'U':[(0,3),(1,2)]}[k][flag])]
                err=data[ids].mean(0)-data.mean(0)
                total+=float(err@err)
            assert abs(total/8-row['V_'+k])<1e-10
        with patch('fit.write'):
            assert len(diagnostics(M,b,u,code,[plan(0,3)]))==4
    with patch('evaluate.log'):
        g=[1,-1,-2,-3]
        v,back,rec=score_if(g,g,'test',[('x',[1]),('y',[1,2,3])],{})
        assert rec['mean']==.5 and rec['correct']==1 and len(g)==4
    print('PASS CPU inverse isolation gradients Hessian optimizer autograd exact noise expectation IF question weighting')

cpu()
meter('numeric',run)
