"""Seal both endpoint decisions and all non-gold grouping data before scoring."""
import gzip
from store import *
from events import run
from heapcheck import full


def flags(z):
    h,u = z['state']
    assert int(h[0])==0 and len(h)==4 and 0<=u<=3
    assert z['C4']==4*z['V4']<=z['C32'] and sorted(z['order'])==list(range(32))
    assert 4<=z['arrived']<=7 and max(z['order'][:4])<=6
    row = dict(h=h,u=u,h0=z['h0'],C4=z['C4'],C32=z['C32'],c=z['C32']-z['C4'],
        same=int(z['a4']==z['a32']),zero_length=int(0 in z['fees']),free=int(z['C4']==z['C32']),
        **{k:z[k] for k in ('crossing','simultaneous','tie4','tie32','tie0')})
    for suffix,v in [('No','No'),('ERR','ERR'),('empty','')]:
        for i in ('4','32'):
            row['win'+i+'_'+suffix] = int(z['a'+i]==v)
    return row


if __name__=='__main__':
    guard('input')
    items,stream = inputs()
    files,keys = [],set()
    events = 0
    for f,b,name in chunks():
        budget()
        path = P/(name+'.events.gz')
        with gzip.open(path,'xt',encoding='utf8',compresslevel=2) as out:
            for tag,obj,idx in paths(items,stream,f,b):
                a = other = None
                try:
                    key = tuple(tag[k] for k in KEY)
                    assert key not in keys
                    keys.add(key)
                    a = run(source(obj,idx))
                    other = full([obj['answers'][i] for i in idx],[obj['fees'][i] for i in idx])
                    assert a==other
                    row = dict(**tag,**flags(a))
                    events += len(a['events'])
                    proof = hashlib.sha256(json.dumps(other,sort_keys=True).encode()).hexdigest()
                    out.write(json.dumps([row,list(idx),a,proof],separators=(',',':'))+'\n')
                except Exception:
                    check(False,'first event discrepancy',tag,a,other)
        files.append(path)
        if b==3:
            print('Blind fold',f,now(),flush=True)
    assert len(keys)==40000
    save(P/'blind.json',dict(rows=len(keys),events=events,compared=len(keys)))
    seal('blind',files+[P/'blind.json'])
