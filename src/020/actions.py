"""Offline rank construction on single-window questions only."""
from source import *
from bisect import bisect_left,bisect_right
from fractions import Fraction as F
from statistics import median
from math import ceil

RULES = 'LEURCMSG'


def scale(a):
    assert np.isfinite(a).all() and a.max()<=1e-5 and a.min()>=-2**62/len(a)/10**6
    return F(int(np.rint(1e6*a).astype(np.int64).sum()),len(a))


def rank(h,x):
    assert h
    return F(bisect_left(h,x)+bisect_right(h,x),2*len(h))


def cmp(x,y):
    return 1+int(y>x)-int(y<x)


def decide(x,y,within=False):
    r,c,m,s = [cmp(a,b) for a,b in zip(x,y,strict=True)]
    if within:
        assert (r-1)*(c-1)>=0
        return bytes((r,c,s))
    return bytes((2,0,1,r,c,m,s,2-s))


def build(ids,shared,ref,meta,pairs,scores):
    assert not set(shared)&set(ref)
    pools = {h:[] for h in HALVES}
    lens = {h:[] for h in HALVES}
    for side in ids:
        for q in ref:
            if q in side:
                loc = side[q]
                h = half(loc[0])
                for j in meta[loc][0]:
                    pools[h].append(scores[loc][j])
                    lens[h].append(meta[loc][2][j])
    summary = []
    for h in HALVES:
        assert pools[h]
        for name,v in [('score',pools[h]),('length',lens[h])]:
            v.sort()
            unit = 10**6 if name=='score' else 1
            row = dict(half=h,measure=name,n=len(v),median=F(median(v))/unit)
            for k in (5,25,75,95):
                row['p'+str(k)] = F(v[(len(v)*k-1)//100],unit)
            summary.append(row)
    mids = {h:median(p) for h,p in pools.items()}
    points = {}
    for loc,t in meta.items():
        h = half(loc[0])
        for i in t[0]:
            x = scores[loc][i]
            points[loc,i] = (x,rank(pools[h],x),x-mids[h],-t[2][i])
    actions = {}
    for q in shared:
        e,l = [side[q] for side in ids]
        actions[q] = [[decide(points[a,i],points[b,j],a==b) for i,j,_,_ in edges]
                      for (a,b),edges in zip([(e,l),(e,e),(l,l)],pairs[q][:3],strict=True)]
    return pools,summary,points,actions


def run():
    guard('pairs')
    ids,index,shared,ref = load('groups.bin')
    meta,pairs = load('eligible.bin')
    n,lo,hi,pos = 0,0.,-1e50,0
    scores = {}
    for s in STEPS:
        k = 0
        for col, in batches('actions',s):
            for j in range(0,len(col),16):
                vals = []
                for i,t in enumerate(col.slice(j,16)):
                    assert t.is_valid and not t.values.null_count
                    a = t.values.to_numpy().astype('float64',copy=False)
                    assert len(a)==meta[s,k][2][i]
                    vals.append(scale(a))
                    lo,hi = min(lo,float(a.min())),max(hi,float(a.max()))
                    pos += int((a>0).sum())
                    n += len(a)
                scores[s,k] = vals
                k += 1
        budget()
    assert (n,lo,hi,pos)==(895846046,-18.669922,0,0)
    pools,summary,points,actions = build(ids,shared,ref,meta,pairs,scores)
    dump('ranks.bin',(pools,points))
    dump('actions.bin',actions)
    save(P/'reference.json',summary)
    save(P/'scale.json',dict(tokens=n,minimum=lo,maximum=hi,positive=pos))
    lock('actions',['actions.bin','actions.access','ranks.bin','reference.json','scale.json'],'pairs')


if __name__=='__main__':
    run()
