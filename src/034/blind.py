"""One-candidate scores in anonymous physical order. No pairing here."""
from common import *
from cache import features
from design import jobs,name
import torch as t
import math,re

def references(scales):
    blob=source('weights.json').read_bytes()
    out={}
    for key in 'ABT':
        [block]=re.findall(rb'"'+key.encode('ascii')+rb'"\s*:\s*(\{[^{}]*\})',blob)
        x=json.loads(block)
        assert x['head']==key and len(x['w'])==(0 if key=='A' else 1024)
        assert all(math.isclose(i,j,rel_tol=1e-12,abs_tol=1e-12) for i,j in zip(scales,x['scales'][:2],strict=True))
        out[key]=x['w']
    return out

def models():
    verify('design')
    verify('fits')
    sc=read(P/'scales.json')
    for code,w in references(sc).items():
        yield code,(code,t.tensor(w),sc)
    for job in jobs():
        key=name(*job)
        w=t.tensor(read(P/(key+'.json')))
        assert w.shape==(1024,)
        yield key,(job[3],w,sc)

def single(s,h,param):
    code,w,(r,k)=param
    if code=='A':
        return s/r
    residual=float(w.dot(h))/k
    return residual if code=='T' else s/r+residual

def predict(s,H,param):
    # Each row has no dependence on any other row.
    code,w,(r,k)=param
    values=t.tensor([single(a,b,param) for a,b in zip(s.tolist(),H.unbind(),strict=True)])
    alt=s/r if code=='A' else H.mv(w/k)+(s/r if code=='B' else 0.)
    err=(values-alt).abs()
    assert t.isfinite(values).all() and (err<=1e-8*(1+alt.abs())).all()
    return values,float(err.max())

def run():
    lock()
    heads=dict(models())
    assert len(heads)==131
    rows=[]
    for key in ['new','guard']:
        s,H,_=features(key)
        with (P/(key+'.blind')).open('xb') as stream:
            for idx,(tag,p) in enumerate(heads.items()):
                start=time.perf_counter()
                values,err=predict(s,H,p)
                stream.write(values.numpy().tobytes())
                rows.append(dict(feed=key,model=tag,position=idx,n=len(values),max_error=err,seconds=time.perf_counter()-start))
    csvout(P/'blind.csv',rows)
    seal('blind',['new.blind','guard.blind','blind.csv','fits.lock'])
    print('sealed',sum(x['n'] for x in rows))

if __name__=='__main__':
    cpu()
    meter('blind',run)
