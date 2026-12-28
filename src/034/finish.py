"""Same Hessian and convergence tests. Use local OpenBLAS for the matrix product."""
import portable
import numpy as np
import fit
from fit import *

def product_hessian(M,prob,reg):
    mat=M.numpy()
    p=prob.numpy()
    H=((4./len(p))*mat.T)@(mat*(p*(1-p))[:,None])
    H.flat[::len(H)+1]+=reg
    return t.from_numpy(H)

fit.hessian=product_hessian

def prefix():
    lock()
    verify('design')
    verify('interrupted3')
    X=t.frombuffer(bytearray((P/'train.bin').read_bytes()),dtype=t.float64).reshape(2048,1025)
    u=t.tensor([1.,-1.]).repeat(1024)
    plans=read(P/'plans.json')
    assert plans==[plan(i) for i in range(16)]
    records=lines(P/'completed.jsonl')
    assert len(records)==95
    for rec,job in zip(records,list(jobs())[:95],strict=True):
        b,h,k,head=job
        ids=plans[b][k+str(h)]
        file=P/(name(*job)+'.json')
        assert rec['model']==name(*job) and digest(file)==rec['weight_sha']
        w=t.tensor(read(file))
        obj,grad=optimality(X[ids,1:],X[ids,0] if head=='B' else t.zeros(1024),u[ids],w)
        assert abs(obj-rec['objective'])<=1e-8 and float(grad.abs().max())<=1e-7
    write(P/'validated3.json',dict(at=now(),checked=95))
    print('autograd checked 95 completed slots')

def complete():
    assert read(P/'validated3.json')['checked']==95
    verify('interrupted3')
    assert int(sys.argv[1])>=95
    portable.run()

if __name__=='__main__':
    portable.faulthandler.enable()
    cpu()
    meter('finish_'+sys.argv[1],prefix if sys.argv[1]=='audit' else complete)
