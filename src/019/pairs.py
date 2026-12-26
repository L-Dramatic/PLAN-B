"""Score/acc only. No access to rollout probabilities before the pair lock."""
from common import *
from fetch import ANS,batches
from bind import tokens
from collections import Counter,defaultdict
import numpy as np

EOS = 151643


def flags(a):
    noend = a[-1]!=EOS
    body = a if noend else a[:-1]
    loop = len(body)>=128 and np.array_equal(body[-128:-32],body[-96:])
    return tuple(map(int,(noend,len(a)==4096,EOS in a[:-1],len(a)==1 and not noend,loop)))


def pick(E,L,prompt):
    groups = [E,L]
    labels = defaultdict(set)
    keep,raw,complete = [],[],[]
    for side in groups:
        seen,ok,passed = {},[],[]
        for i,(x,y,f) in enumerate(side):
            labels[x].add(y)
            if y:
                passed.append(i)
                if not (f[0] or f[2] or f[3]):
                    ok.append(i)
                    seen.setdefault(x,i)
        keep.append(list(seen.values()))
        raw.append(passed)
        complete.append(len(ok))
    conflict = sum(len(v)>1 for v in labels.values())
    both = all(raw)
    sets = dict(same=[],p0=[],match=[],filtered=[])
    triples = []
    unrestricted = False
    if both and not conflict:
        for i in keep[0]:
            e = E[i][0]
            for j in keep[1]:
                b = L[j][0]
                if e==b:
                    sets['same'].append((i,j))
                    continue
                sets['p0'].append((i,j))
                u,v = len(e)//4,len(b)//4
                if 10*max(u,v)>11*min(u,v):
                    continue
                sets['match'].append((i,j))
                if not (E[i][2][4] or L[j][2][4]):
                    sets['filtered'].append((i,j))
                for k in keep[1]:
                    a = L[k][0]
                    if a!=e and a!=b:
                        unrestricted = True
                        w = len(a)//4
                        if prompt+max(u,v,w)<=2048:
                            triples.append((abs(u-v),i,j,k,u,v,w))
    reason = ('not11' if not both else 'conflict' if conflict else 'incomplete' if not all(keep)
              else 'identical' if not sets['p0'] else 'length' if not sets['match'] else 'included')
    return dict(raw=raw,complete=complete,keep=keep,conflict=conflict,sets=sets,reason=reason,
                triple=min(triples,default=None),unrestricted=int(unrestricted),
                flags=[[f for x,y,f in side] for side in groups])


def run():
    guard('binding')
    kept = load('binding.bin')[-1]
    index = {v[i]:(q,i) for q,v in kept.items() for i in (0,1)}
    totals,lengths,cache,data = Counter(),{}, {},{}
    for s in STEPS:
        k = 0
        ns = []
        for batch in batches(s,ANS):
            resp,reward,acc = batch.columns
            for j in range(0,len(resp),16):
                items = []
                for i in range(j,j+16):
                    a = tokens(resp[i],4096)
                    y = reward[i].as_py()
                    assert y in (0,1) and y==acc[i].as_py()
                    f = flags(a)
                    totals.update(dict(zip(('non_eos','limit','internal','only_eos','loop'),f)))
                    totals['rows'] += 1
                    totals['tokens'] += len(a)
                    ns.append(len(a))
                    items.append((a.tobytes(),int(y),f))
                if (s,k) in index:
                    q,i = index[s,k]
                    if i==0:
                        cache[q] = items
                    else:
                        data[q] = pick(cache.pop(q),items,kept[q][-1])
                k += 1
        assert k==256 and len(ns)==4096
        lengths[s] = ns
        budget()
    assert not cache and data.keys()==kept.keys() and totals['rows']==524288
    dump('pairs.bin',(data,lengths))
    save(P/'quality.json',totals)
    lock('pairs',['pairs.bin','quality.json'],'binding')


if __name__=='__main__':
    run()
