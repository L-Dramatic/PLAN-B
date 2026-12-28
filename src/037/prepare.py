"""Only construction sees mapped training fields. Anonymous routing is sealed separately."""
import numpy as np
import random,itertools
from collections import Counter
from common import *

def restore(x,m):
    a=x[m['inverse']]
    b=np.empty_like(x)
    b[m['order']]=x
    assert np.array_equal(a,b)
    return a,b

def feed(key):
    n,seed={'new':(8192,33034),'guard':(1161,33035)}[key]
    m=read(source(key+'.map'))
    rows=lines(source(key+'.scores'))
    raw=source(key+'.f32').read_bytes()
    order=list(range(n))
    random.Random(seed).shuffle(order)
    assert order==m['order'] and len(raw)==n*4096
    assert all(len(m[x])==n for x in ['inverse','hashes','tokens'])
    s=[]
    for j,(i,row) in enumerate(zip(order,rows,strict=True)):
        assert m['inverse'][i]==j and row['status']=='ok'
        assert row['vec_sha']==hashlib.sha256(raw[j*4096:(j+1)*4096]).hexdigest()
        assert row['input_hash']==m['hashes'][i]
        assert row['tokens']==m['tokens'][i]==row['last']+1
        val=float.fromhex(row['logit'])
        assert val.hex()==row['logit']
        s.append(val)
    H=np.frombuffer(raw,dtype=np.float32).reshape(n,1024)
    assert np.isfinite(H).all() and np.isfinite(s).all()
    physical=np.column_stack((np.array(s,np.float64),H))
    assert physical.dtype==np.float64
    both=restore(physical,m)
    return physical,both,m

def split(keys,size=256):
    n=4*size
    assert len(keys)==len(set(keys))==n
    def pair(i):
        raw=keys[i].encode('utf8')
        return hashlib.sha256(b'plan-b-035-v1|'+raw).digest(),raw
    order=sorted(range(n),key=pair)
    fold=[None]*n
    for i,q in enumerate(order):
        fold[q]=i//size
    alt=sorted((hashlib.sha256(('plan-b-035-v1|'+v).encode()).hexdigest(),v.encode(),j) for j,v in enumerate(keys))
    assert all(fold[row[2]]==j//size for j,row in enumerate(alt))
    return fold

def plan(m,size=256):
    keys=m['keys']
    fold=split([r['key'] for r in keys],size)
    answers=[sig(r['answer_pair']) for r in keys]
    assert len(set(answers))==len(fold)
    n=8*len(fold)
    assert all(len(m[x])==n for x in ['order','inverse','tokens','hashes'])
    assert all(m['order'][m['inverse'][j]]==j for j in range(n))
    routes=[]
    counts=[]
    for f in range(4):
        tr=[i for i,z in enumerate(fold) if z!=f]
        va=[i for i,z in enumerate(fold) if z==f]
        pos=[j for j,i in enumerate(m['order']) if fold[i//8]==f]
        assert (len(tr),len(va),len(pos))==(3*size,size,8*size)
        assert pos==sorted(m['inverse'][8*i+j] for i in va for j in range(8))
        inter=len({m['hashes'][8*i+j] for i in tr for j in range(8)}&
                  {m['hashes'][8*i+j] for i in va for j in range(8)})
        assert inter==0
        assert not set(tr)&set(va) and not {answers[i] for i in tr}&{answers[i] for i in va}
        routes.append(dict(train=tr,eval=va,positions=pos))
        info={}
        for field,names in dict(answer=['response_a','response_b'],criterion=['criteria_x','criteria_y'],scenario=['scenario_x','scenario_y']).items():
            def group(ids):
                return {keys[i]['hashes'][name] for i in ids for name in names}
            info[field+'_overlap']=len(group(tr)&group(va))
        for a,kind in enumerate('KS'):
            def cost(ids):
                return sum(sum(m['tokens'][8*i+4*a:8*i+4*a+4]) for i in ids)
            counts.append(dict(fold=f,arm=kind,train=len(tr),rows=2*len(tr),x=len(tr),y=len(tr),candidates=len(tr)*4,
                eval=len(va),eval_arm_candidates=len(va)*4,train_tokens=cost(tr),eval_tokens=cost(va),
                key_overlap=0,pair_overlap=0,input_overlap=inter,**info))
    assert sorted(j for v in routes for j in v['positions'])==list(range(n))
    assert Counter(i for v in routes for i in v['train'])==Counter({i:3 for i in range(4*size)})
    return routes,counts

def projection(canonical,ids,kind):
    a=0 if kind=='K' else 4
    rows=canonical.reshape(-1,8,canonical.shape[1])[ids,a:a+4]
    return (rows[:,0::2]-rows[:,1::2]).reshape(2*len(ids),-1)

def build():
    lock()
    write(P/'first.json',dict(at=now()))
    physical,(x,y),m=feed('new')
    routes,counts=plan(m)
    assert all(m['length'][i:i+8]==m['length'][i:i+2]*4 for i in range(0,8192,8))
    assert sig(routes)=='d178a8be161a77db17ed751aec305a0529fc37e18f7dbcf6c78cb8c4eebebf7f'
    write(P/'new.layout',dict(keys=[q['key'] for q in m['keys']],criteria=[[q['hashes'][v] for v in ('criteria_x','criteria_y')] for q in m['keys']],
        length=m['length'],tokens=m['tokens'],order=m['order'],inverse=m['inverse'],routes=routes))
    savearr('new.physical',physical)
    paths=['first.json','new.layout','new.physical','folds.csv']
    for f,route in enumerate(routes):
        for a,kind in [(1,'S')]:
            Z=projection(x,route['train'],kind)
            j=np.array([8*i+4*a+offset for i in route['train'] for offset in (0,2)])
            assert Z.shape==(1536,1025) and np.array_equal(Z,y[j]-y[j+1])
            file=f'train{f}.npy'
            savearr(file,Z)
            seal(f'train{f}',[file])
            paths.extend([file,f'train{f}.lock'])
    for item in counts:
        item['split_sha']=sig(routes)
    with (HIST/'folds.csv').open(encoding='utf8') as src:
        assert list(csv.DictReader(src))==[{k:str(v) for k,v in row.items()} for row in counts]
    csvout(P/'folds.csv',counts)
    seal('design',paths)

def route():
    lock()
    verify('fits')
    verify('scales')
    verify('design')
    phys,_,g=feed('guard')
    savearr('guard.physical',phys)
    write(P/'guard.layout',{k:g[k] for k in ['keys','inverse','order']})
    x=loadarr('new.physical')
    layout=read(P/'new.layout')
    feeds=['guard.physical','new.physical']
    for f,r in enumerate(layout['routes']):
        assert len(r['positions'])==2048
        file=f'anonymous{f}.npy'
        savearr(file,x[r['positions']])
        feeds.append(file)
    seal('feeds',feeds)
    seal('routing',['guard.layout','new.layout','feeds.lock','fits.lock','design.lock'])
