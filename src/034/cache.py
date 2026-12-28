"""Only the three sealed FP32 feature stores. No original token sequences."""
import torch as t
import random,math
from common import *
from design import plan

def restore(x,layout):
    a=x[layout['inverse']]
    b=t.empty_like(x)
    b[layout['order']]=x
    assert t.equal(a,b)
    return a,b

def features(key):
    n,seed={'old':(4096,33033),'new':(8192,33034),'guard':(1161,33035)}[key]
    m=read(source(key+'.map'))
    scores=lines(source(key+'.scores'))
    buf=bytearray(source(key+'.f32').read_bytes())
    assert len(buf)==4096*n
    order=list(range(n))
    random.Random(seed).shuffle(order)
    assert order==m['order']
    assert all(len(m[a])==n for a in ['inverse','tokens','hashes'])
    for j,(i,row) in enumerate(zip(order,scores,strict=True)):
        assert m['inverse'][i]==j
        assert m['tokens'][i]==row['tokens']==1+row['last']
        assert row['input_hash']==m['hashes'][i] and row['status']=='ok'
        assert row['vec_sha']==hashlib.sha256(buf[4096*j:4096*(j+1)]).hexdigest()
        assert float.fromhex(row['logit']).hex()==row['logit']
    s=t.tensor([float.fromhex(x['logit']) for x in scores])
    H=t.frombuffer(buf,dtype=t.float32).reshape(n,1024).double()
    assert t.isfinite(s).all() and t.isfinite(H).all()
    return s,H,m

def build():
    lock()
    assert inputs()==read(OUT/'inputs.json')
    write(P/'opened.json',dict(at=now()))
    s,H,m=features('old')
    keys=m['keys']
    assert len(keys)==len(set(x for x,y in keys))==1024 and len(set(y for x,y in keys))==512
    assert all(x[1]==keys[j^1][1] for j,x in enumerate(keys))
    (s,s2),(H,H2)=restore(s,m),restore(H,m)
    d=s[::2]-s[1::2]
    D=H[::2]-H[1::2]
    assert t.equal(d,-s2.reshape(-1,2).diff().flatten())
    assert t.equal(D,-H2.reshape(-1,2,1024).diff(dim=1).squeeze(1))
    r,k=[float(x.square().mean().sqrt()) for x in (d,D)]
    for scale,x in [(r,d),(k,D)]:
        assert scale>0 and math.isfinite(scale)
        assert math.isclose(scale,float(x.norm())/math.sqrt(x.numel()),rel_tol=1e-12)
    with (P/'train.bin').open('xb') as out:
        out.write(t.column_stack((d/r,D/k)).numpy().tobytes())
    write(P/'scales.json',[r,k])
    write(P/'alignment.json',dict(keys=keys,order=m['order'],inverse=m['inverse']))
    tokens=[a+b for a,b in zip(m['tokens'][::2],m['tokens'][1::2])]
    alloc=[]
    plans=[]
    for b in range(16):
        schedule=plan(b)
        plans.append(schedule)
        counts={key:sum(tokens[i] for i in subset) for key,subset in schedule.items()}
        for key,subset in schedule.items():
            strategy,h=key
            half=int(h)
            cost=counts[key]
            complement=counts[strategy+str(1-half)]
            assert cost+complement==sum(tokens)==789738
            alloc.append(dict(b=b,half=half,arm=strategy,rows=len(subset),questions=len(set(i//2 for i in subset)),
                x=sum(i%2==0 for i in subset),y=sum(i%2 for i in subset),shared=512,coverage=2048,
                tokens=cost,other_half=complement,half_gap=cost-complement,DU_gap=counts['D'+h]-counts['U'+h]))
    write(P/'plans.json',plans)
    csvout(P/'allocation.csv',alloc)
    seal('design',['opened.json','train.bin','scales.json','alignment.json','plans.json','allocation.csv'])
    print('design locked',len(alloc))

if __name__=='__main__':
    cpu()
    meter('build',build)
