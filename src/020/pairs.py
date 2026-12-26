"""Keep all slots for conflict checks. Construct pairs without any scores."""
from source import *
from collections import Counter,defaultdict
from itertools import combinations,product

EOS = 151643


def qualify(group,seen):
    slots,ids,lengths,loops = [],[],[],[]
    for i,a in enumerate(group):
        identity = seen.setdefault(a.tobytes(),len(seen))
        if len(a)>=2 and a[-1]==EOS and EOS not in a[:-1] and identity not in ids:
            slots.append(i)
        ids.append(identity)
        lengths.append(len(a))
        body = a[:-1] if a[-1]==EOS else a
        loops.append(len(body)>=128 and np.array_equal(body[-128:-32],body[-96:]))
    return slots,ids,lengths,loops


def edges(a,b,within=False):
    candidates = combinations(a[0],2) if within else product(a[0],b[0])
    out = []
    same = 0
    for i,j in candidates:
        if a[1][i]==b[1][j]:
            same += 1
            continue
        u,v = sorted((a[2][i],b[2][j]))
        if 10*v<=11*u:
            out.append((i,j,int(not (a[3][i] or b[3][j])),int(20*v<=21*u)))
    return out,same


def run():
    guard('binding')
    ids,index,shared,ref = load('groups.bin')
    test = set(shared)
    meta,pairs,cache = {},{},{}
    counts = defaultdict(Counter)
    for s in STEPS:
        k = 0
        for col, in batches('pairs',s):
            for off in range(0,len(col),16):
                q = index[s,k]
                seen = cache.pop(q,{})
                aa = [tokens(t,4096) for t in col.slice(off,16)]
                a = meta[s,k] = qualify(aa,seen)
                row = counts[half(s)+'_'+('eval' if q in test else 'ref')]
                row['groups'] += 1
                row['effective'] += int(bool(a[0]))
                row['kept'] += len(a[0])
                for i,t in enumerate(aa):
                    bad,full = int(t[-1]!=EOS),int(len(t)==4096)
                    row.update(dict(rows=1,nonEOS=bad,cap=full,intersection=bad*full,loop=int(a[3][i]),
                               internal=int(EOS in t[:-1]),only=int(not bad and len(t)==1),tokens=len(t)))
                if q in test:
                    if s<=64:
                        cache[q] = seen
                    else:
                        e = meta[ids[0][q]]
                        x,n = edges(e,a)
                        pairs[q] = (x,edges(e,e,True)[0],edges(a,a,True)[0],n)
                k += 1
        budget()
    assert not cache and set(pairs)==test
    assert [sum(r[k] for r in counts.values()) for k in ['rows','tokens','nonEOS','cap']]==[524288,895846046,38622,38655]
    dump('eligible.bin',(meta,pairs))
    save(P/'flags.json',counts)
    lock('pairs',['eligible.bin','flags.json','pairs.access'],'binding')


if __name__=='__main__':
    run()
