"""No label, pair or question maps in this process."""
from common import *
import numpy as np

def single(s,h,param):
    if param is None:
        return float(s)
    r,k,w=param
    return float(s/r+(h@w)/k)

def match(a,b):
    assert np.isfinite(a).all() and np.isfinite(b).all() and a.shape==b.shape
    diff=np.abs(a-b)
    assert np.all(diff<=1e-9*(1+np.maximum(np.abs(a),np.abs(b))))
    assert np.array_equal(np.sign(a),np.sign(b))
    return float(diff.max())

def predict(x,param):
    v=np.array([single(row[0],row[1:],param) for row in x])
    if param is None:
        alt=x[:,0].copy()
    else:
        r,k,w=param
        alt=x[:,0]/r+np.einsum('ij,j->i',x[:,1:],w/k)
    return v,match(v,alt)

def params(model):
    if model=='A':
        return None
    header=read(P/(model+'.json'))
    return (*header['scales'],loadarr(model+'.npy'))

def run():
    lock()
    verify('fits')
    verify('feeds')
    records=[]
    files=[]
    for model,feed in [('A','new.physical')]+[(tag(f,s,k),f'anonymous{f}.npy') for f,s,k in slots()]:
        p=params(model)
        for key,file in [('new',feed),('guard','guard.physical')]:
            x=loadarr(file)
            n=1161 if key=='guard' else 8192 if model=='A' else 2048
            assert x.shape==(n,1025)
            start=time.perf_counter()
            score,err=predict(x,p)
            records.append(dict(model=model,feed=key,n=n,error=err,seconds=time.perf_counter()-start))
            path=model+'.'+key+'.scores'
            files.append(path)
            savearr(path,score)
    assert len(set(files))==34 and sum(r['n'] for r in records)==60697
    csvout(P/'blind.csv',records)
    seal('blind',files+['blind.csv','fits.lock','feeds.lock'])
