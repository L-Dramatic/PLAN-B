"""CPU fits access old K only. Blind evaluation writes flat scores before any evaluation pairing."""
import random,math
from common import *
import torch as t
import heads as a
import fitcheck as b

def load(key):
    verify(key+'_features')
    verify(key+'_map')
    plan=read(P/(key+'.map'))
    records=lines(P/(key+'.scores'))
    seq=lines(P/(key+'.ids'))
    buf=bytearray((P/(key+'.f32')).read_bytes())
    n,seed={'old':(4096,33033),'new':(8192,33034),'guard':(1161,33035)}[key]
    order=list(range(n))
    random.Random(seed).shuffle(order)
    assert len(buf)==4096*n and order==plan['order']
    for j,(k,row,ids) in enumerate(zip(order,records,seq,strict=True)):
        assert plan['inverse'][k]==j
        assert sig(ids)==row['input_hash']==plan['hashes'][k]
        assert row['tokens']==len(ids)==plan['tokens'][k]==row['last']+1
        assert hashlib.sha256(buf[j*4096:(j+1)*4096]).hexdigest()==row['vec_sha']
        if key!='new':
            assert row['logit']==plan['reference'][k],(key,j,'replay')
    data=(t.tensor([float.fromhex(x['logit']) for x in records]),
          t.frombuffer(buf,dtype=t.float32).reshape(n,1024).double(),
          t.tensor([float(plan['length'][k]) for k in order]))
    assert all(t.isfinite(x).all() for x in data)
    return data,plan

def canonical(data,plan):
    first=tuple(x[plan['inverse']] for x in data)
    second=b.scatter(data,plan['order'])
    assert all(t.equal(x,y) for x,y in zip(first,second))
    return first,second

def encode(head):
    code,s,w=head
    return dict(head=code,scales=s,w=w.tolist())

def models():
    verify('final')
    params=read(P/'weights.json')
    out={k:(k,v['scales'],t.tensor(v['w'])) for k,v in params.items()}
    assert ''.join(out)==a.HEADS and all(encode(h)==params[k] for k,h in out.items())
    return out

def train():
    lock()
    raw,plan=load('old')
    x,y=canonical(raw,plan)
    keys=plan['keys']
    assert len(set(k for k,g in keys))==1024
    assert all(keys[j][1]==keys[j^1][1] for j in range(1024))
    tr,va=[set(g for k,g in items) for items in [keys[:768],keys[768:]]]
    assert len(tr)==384 and len(va)==128 and not tr&va
    write(P/'split.json',dict(fit=keys[:768],choice=keys[768:]))
    rows,checks,selection=[],[],[]
    chosen={}
    def fit(code,reg,stage):
        head,rec=a.optimize(code,reg,features,[stage,code,reg])
        audit=b.check(tuple(v[:limit] for v in y),head,rec)
        rows.append(dict(stage=stage,**rec,**audit,weight_digest=sig(encode(head))))
        log(P/'fits.jsonl',metrics=rows[-1],model=encode(head))
        return head
    limit=3072
    features=a.scale(tuple(v[:limit] for v in x))
    valid=tuple(v[limit:] for v in x)
    alt=tuple(v[limit:] for v in y)
    left,right=list(range(0,1024,2)),list(range(1,1024,2))
    for code in a.HEADS[1:]:
        for reg in a.GRID:
            head=fit(code,reg,'selection')
            vals,seconds=a.predict(valid,head)
            g=b.direct(alt,head,left,right)
            stats=b.compare(vals,g,left,right)
            scores=a.rank(vals)
            assert scores==b.validate(g)
            log(P/'validation.jsonl',head=code,reg=reg,scores=vals,independent=g)
            selection.append(dict(head=code,reg=reg,n=256,**scores,seconds=seconds,**{k:v for k,v in stats.items() if k in ('max_error','near')}))
        chunk=selection[-4:]
        chosen[code]=a.choose(chunk)
        assert b.select(chunk)==chosen[code]
        for row in chunk:
            row['chosen']=int(row['reg']==chosen[code])
    assert len(selection)==24
    csvout(P/'selection.csv',selection)
    write(P/'choice.json',dict(scales=features['scales'],reg=chosen))
    seal('choice',['old_features.lock','old_map.lock','split.json','validation.jsonl','selection.csv','choice.json'])
    verify('choice')
    limit=4096
    features=a.scale(x)
    params={'A':encode(('A',features['scales'],t.empty(0)))}
    for code,reg in read(P/'choice.json')['reg'].items():
        params[code]=encode(fit(code,reg,'final'))
    assert len(rows)==30
    write(P/'weights.json',params)
    csvout(P/'fit.csv',rows)
    seal('final',['choice.lock','weights.json','fit.csv','fits.jsonl','optimization.jsonl'])
    for h in models().values():
        if h[0]!='A':
            [row]=[r for r in rows[-6:] if r['head']==h[0]]
            assert row['weight_digest']==sig(encode(h))
    print('30 fits verified and sealed')

def predict():
    lock()
    verify('choice')
    heads=models()
    files=['final.lock']
    times=[]
    for k in ['new','guard']:
        raw,_=load(k)
        scores={}
        for code,h in heads.items():
            vals,seconds=a.predict(raw,h)
            s,z,l=raw
            _,(r,v,u),w=h
            base=s/r
            other=base if code=='A' else base+l/u*w[0] if code=='L' else (z/v)@w+(0 if code=='T' else base)
            assert t.allclose(t.tensor(vals),other,rtol=1e-10,atol=1e-10)
            scores[code]=vals
            times.append(dict(feed=k,head=code,n=len(vals),seconds=seconds,max_error=float((t.tensor(vals)-other).abs().max())))
        write(P/(k+'.blind'),scores)
        files.extend([k+'.blind',k+'_features.lock',k+'_map.lock'])
    csvout(P/'timings.csv',times)
    seal('predictions',files+['timings.csv'])
    print('blind predictions sealed')

if __name__=='__main__':
    with t.no_grad():
        cpu()
        meter(sys.argv[1],{'fit':train,'predict':predict}[sys.argv[1]])
