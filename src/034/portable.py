"""Recovery after native failure in torch Cholesky. Only change the linear algebra backend."""
import numpy as np
import fit as solver

def cholesky(H,rhs):
    # Same lower triangle and FP64 system. Explicit forward/back substitution.
    L=np.linalg.cholesky(H.numpy())
    y=rhs.numpy().copy()
    n=len(y)
    for i in range(n):
        y[i]=(y[i]-L[i,:i]@y[:i])/L[i,i]
    U=L.T.copy()
    for j in reversed(range(n)):
        y[j]=(y[j]-U[j,j+1:]@y[j+1:])/U[j,j]
    x=t.from_numpy(y)
    assert (H@x-rhs).abs().max()<=1e-9*(1+rhs.abs().max())
    return x

solver.solve=cholesky
import faulthandler
from fit import *

def run():
    lock()
    verify('design')
    verify('interrupted')
    verify('interrupted2')
    assert not (P/'fits.lock').exists()
    plans=read(P/'plans.json')
    assert plans==[plan(i) for i in range(16)]
    X=t.frombuffer(bytearray((P/'train.bin').read_bytes()),dtype=t.float64).reshape(2048,1025)
    u=t.tensor([1.,-1.]).repeat(1024)
    M=X[:,1:].contiguous()
    base={'B':X[:,0].contiguous(),'T':t.zeros(2048)}
    alloc={(int(x['b']),int(x['half']),x['arm']):x for x in csv.DictReader((P/'allocation.csv').read_text().splitlines())}
    records=lines(P/'completed.jsonl')
    seq=list(jobs())
    assert 34<=len(records)<=128
    for i,rec in enumerate(records):
        job=seq[i]
        assert rec['model']==name(*job)
        assert rec['weight_sha']==digest(P/(rec['model']+'.json'))
        assert rec['gradient']<=1e-7 and rec['independent_gradient']<=1e-7
        rec.pop('at')
    if sys.argv[1]=='audit':
        assert len(records)==34
        for j,rec in enumerate(records):
            rep,h,k,head=seq[j]
            ids=plans[rep][k+str(h)]
            w=t.tensor(read(P/(rec['model']+'.json')))
            obj,grad=optimality(M[ids],base[head][ids],u[ids],w)
            assert abs(obj-rec['objective'])<=1e-8 and float(grad.abs().max())<=1e-7
        write(P/'validated2.json',dict(at=now(),completed=34,first_missing=name(*seq[34])))
        print('34 completed parameter records verified without updates')
        return
    assert read(P/'validated2.json')['completed']==34
    start=int(sys.argv[1])
    assert start==len(records)
    for rep,h,k,head in seq[start:start+8]:
        key=name(rep,h,k,head)
        ids=plans[rep][k+str(h)]
        row=alloc[rep,h,k]
        path=key+'.json'
        assert len(ids)==1024 and not (P/path).exists()
        log(P/'progress.jsonl',model=key,peak=guard(),cpu=time.process_time(),elapsed=elapsed())
        w,rec=fit(M[ids],base[head][ids],u[ids],key)
        write(P/path,w.tolist())
        records.append(dict(model=key,head=head,b=rep,half=h,arm=k,rows=len(ids),questions=row['questions'],
                tokens=row['tokens'],**rec,weight_sha=digest(P/path)))
        log(P/'completed.jsonl',**records[-1])
    print('verified prefix',len(records),elapsed(),flush=True)
    if len(records)==128:
        paths=[name(*job)+'.json' for job in seq]
        assert len(set(paths))==128
        csvout(P/'fit.csv',records)
        csvout(P/'gradient.csv',[x for head in 'BT' for x in diagnostics(M,base[head],u,head,plans)])
        seal('fits',paths+['fit.csv','gradient.csv','groups_B.json','groups_T.json','design.lock',
             'trace.jsonl','completed.jsonl','interrupted.lock','interrupted2.lock','validated2.json','progress.jsonl'])

if __name__=='__main__':
    faulthandler.enable()
    cpu()
    meter('portable_'+sys.argv[1],run)
