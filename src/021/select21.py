"""Material projection. Only the 794 old triples enter enumeration."""
from common import *
from bridge import extract
from itertools import combinations,product
from array import array
import re,numpy as np,pyarrow as pa,pyarrow.parquet as pq
pa.set_cpu_count(1)
pa.set_io_thread_count(1)

def key(q):
    return hashlib.sha256(('PLAN-B-021-v1|'+q).encode()).hexdigest(),q

def batches(s,teacher=False):
    assert s in STEPS
    cols=['rollout_log_probs'] if teacher else ['step','uid','prompt_token_ids','response_token_ids','score','acc']
    name='teacher' if teacher else 'select21'
    assert sys.argv[1]==name
    path=f'data/step-{s:04d}.parquet'
    assert sha(OLD/path)==read(R/'protocol.json')['history']['files'][path]
    log(P/(name+'.access'),dict(step=s,columns=cols))
    with pq.ParquetFile(OLD/path,pre_buffer=False) as pf:
        assert pf.metadata.num_rows==4096
        k=0
        for batch in pf.iter_batches(columns=cols,batch_size=128,use_threads=False):
            assert len(batch)%16==0 and set(batch.schema.names)==set(cols)
            for i in range(0,len(batch),16):
                yield k,[batch.column(c).slice(i,16) for c in cols]
                k+=1
        assert k==256

def tokens(x,limit):
    assert x.is_valid and not x.values.null_count
    a=x.values.to_numpy()
    assert a.dtype.kind in 'iu' and 0<=min(a)<=max(a)<=151935 and 1<=len(a)<=limit
    return a.astype('<i4',copy=False).tobytes()

def project():
    with (OLD/'binding.bin').open('rb') as f:
        keys=dict(extract(f))
    assert len(keys)==len(set(keys.values()))==27790
    with (PUB/'ledger.csv').open(encoding='utf8') as f:
        parents={r['qid']:r['cell'] for r in csv.DictReader(f) if r['triple']=='1'}
    assert len(parents)==794
    groups={q:{} for q in parents}
    for s in STEPS:
        used=set()
        for k,(steps,uids,ps,answers,score,acc) in batches(s):
            u,=set(uids.to_pylist())
            assert u.strip() and u not in used and steps.to_pylist()==[s]*16
            used.add(u)
            x,=set(tokens(p,1024) for p in ps)
            q=keys[x]
            if q not in groups:
                continue
            side=int(s>64)
            if side in groups[q]:
                continue
            assert array('i',ps[0].as_py()).tobytes()==x
            rows=[]
            for a,b,c in zip(answers,score,acc,strict=True):
                y=b.as_py()
                assert y==c.as_py() and y in [0,1]
                rows.append((tokens(a,4096),int(y)))
            groups[q][side]=((s,k),x,rows)
        budget()
    return parents,groups

def keep(rows,p,seen):
    kept={}
    for i,(x,y) in enumerate(rows):
        assert seen.setdefault(x,y)==y
        t=memoryview(x).cast('i')
        if y and 2<=len(t)<=2048-p and t[-1]==EOS and EOS not in t[:-1]:
            kept.setdefault(x,i)
    return [(i,x,len(x)//4) for x,i in kept.items()]

def choose(e,l,p):
    seen={}
    E,L=keep(e,p,seen),keep(l,p,seen)
    old,new=[],[]
    for i,x,a in E:
        for j,y,b in L:
            if x==y or 10*max(a,b)>11*min(a,b):
                continue
            for k,z,c in L:
                if x==z or y==z:
                    continue
                old.append((abs(a-b),i,j,k))
                lo,hi=min(a,b,c),max(a,b,c)
                if j<k and 10*hi<=11*lo:
                    new.append((hi-lo,i,j,k))
    return min(old,default=None),min(new,default=None)

def alternate(e,l,p):
    # Reverse traversal, decoded integer arrays, unordered late pair first.
    def valid(rows):
        res={}
        for i in reversed(range(len(rows))):
            x,y=rows[i]
            t=tuple(array('i',x))
            if y==1 and 1<len(t) and p+len(t)<=2048 and t.count(EOS)==1 and t[-1]==EOS:
                res[t]=i
        return res
    A,B=valid(e),valid(l)
    orig=best=None
    for a,b in combinations(B,2):
        for x in A:
            if x in (a,b):
                continue
            for y,z in ((a,b),(b,a)):
                diff=abs(len(x)-len(y))
                if 10*diff<=min(len(x),len(y)):
                    v=(diff,A[x],B[y],B[z])
                    if orig is None or v<orig:
                        orig=v
            low,_,high=sorted(map(len,(a,b,x)))
            if high-low<=low//10:
                v=(high-low,A[x],*sorted((B[a],B[b])))
                if best is None or v<best:
                    best=v
    return orig,best

def sample(candidates):
    K=min(48,*map(len,candidates.values()))
    return K,{c:sorted(candidates[c],key=key)[:K if K>=32 else 0] for c in CELLS}

def run():
    guard('freeze')
    parents,groups=project()
    totals={c:[0]*4 for c in CELLS}
    good={c:[] for c in CELLS}
    slots={}
    for q,c in parents.items():
        (a,x,e),(b,y,l)=groups[q][0],groups[q][1]
        assert x==y and c==('E1' if a[0]<=32 else 'E2')+('L1' if b[0]<=968 else 'L2')
        p=len(x)//4
        old,t=choose(e,l,p)
        assert old and (old,t)==alternate(e,l,p)
        _,i,j,k=old
        for h,v in enumerate([1,len(e[i][0])//4,len(l[j][0])//4,len(l[k][0])//4]):
            totals[c][h]+=v
        slots[q]=(old,t)
        if t:
            good[c].append(q)
    assert list(map(sum,zip(*totals.values())))==[794,843143,849952,1008021]
    with (PUB/'materials.csv').open(encoding='utf8') as f:
        assert totals=={r['cell']:[int(r[h]) for h in ['N3','SE','SL','SA']] for r in csv.DictReader(f)}
    K,chosen=sample(good)
    flow=[]
    elig=[]
    for c in CELLS:
        n=len(good[c])
        order=sorted((hashlib.sha256(b'PLAN-B-021-v1|'+q.encode('ascii')).digest(),q) for q in reversed(good[c]))
        assert chosen[c]==[v for _,v in order][:K if K>=32 else 0]
        flow.append(dict(cell=c,parent=totals[c][0],lost=totals[c][0]-n,eligible=n,selected=len(chosen[c]),held=n-len(chosen[c])))
        for q in sorted(q for q,v in parents.items() if v==c):
            elig.append(dict(qid=q,cell=c,eligible=int(q in good[c]),rank=chosen[c].index(q)+1 if q in chosen[c] else 0))
    csvout(P/'flow.csv',flow)
    csvout(P/'eligibility.csv',elig)
    inputs=[]
    source={}
    checks=[]
    for c in CELLS:
        for q in chosen[c]:
            (a,x,e),(b,y,l)=groups[q][0],groups[q][1]
            _,i,j,k=slots[q][1]
            if q==chosen[c][0]:
                checks.extend([len(inputs),len(inputs)+1])
            for loc,r,h in [(a,e,i),(b,l,j),(b,l,k)]:
                seq=r[h][0]
                source[loc,h]=len(inputs)
                inputs.append((x,seq))
    n=sum((len(x)+len(y))//4 for x,y in inputs)
    assert n<=1179648 and len(inputs)==len(source)<=576
    # Hide cell and role order from the scoring process. Selection is unchanged.
    order=sorted(range(len(inputs)),key=lambda i:hashlib.sha256(f'blind-order-021|{i}'.encode()).digest())
    dump('selection.bin',(slots,chosen,source))
    dump('order.bin',order)
    dump('tokens.bin',[inputs[i] for i in order])
    save(P/'recheck.json',[order.index(i) for i in checks])
    save(P/'material.json',dict(anchors=totals,flow=flow,K=K,answers=len(inputs),tokens=n))
    lock('sample',['selection.bin','order.bin','tokens.bin','recheck.json','material.json','flow.csv','eligibility.csv','select21.access'],'freeze')
    print(read(P/'material.json'))

if __name__=='__main__':
    run()
