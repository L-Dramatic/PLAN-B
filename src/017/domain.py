"""Exact arrangement of the P and B domains. No observations or labels."""
from fractions import Fraction as F
from itertools import combinations,product
from functools import lru_cache
from collections import Counter
from math import lcm

TYPES = tuple(product(range(5),repeat=2))[1:]


def patterns(x=4,y=4,start=0):
    if not x+y:
        yield ()
    for i in range(start,len(TYPES)):
        a,b = TYPES[i]
        if a<=x and b<=y:
            for z in patterns(x-a,y-b,i):
                yield ((a,b),)+z


def between(values):
    v = sorted(set(values))
    return sorted(v+[(u+w)/2 for u,w in zip(v,v[1:])])


def arrangement():
    vertical = {F(0),F(1)}
    lines = {(F(0),F(0)),(F(0),F(5))}
    for (x,y),(u,v) in combinations(TYPES,2):
        if x+u>4 or y+v>4:
            continue
        d = y-v
        a = x-u-d
        c = int(x*y>0)-int(u*v>0)
        if c:
            lines.add((F(-a,c),F(-d,c)))
        elif a:
            vertical.add(F(-d,a))
    for (m,b),(n,c) in combinations(lines,2):
        if m!=n:
            vertical.add((c-b)/(m-n))
    ws = between(w for w in vertical if 0<=w<=1)
    return [(w,b) for w in ws for b in between(m*w+r for m,r in lines if 0<=m*w+r<=5)]


def priority(p):
    w,b = p
    return b,abs(w-F(1,2)),-w


def direct(points,zs):
    for w,b in points:
        val = {(x,y):w*x+(1-w)*y+b*int(x*y!=0) for x,y in TYPES}
        yield tuple(tuple(t for t in z if all(val[t]>=val[v] for v in z)) for z in zs)


def ranks(p):
    w,b = p
    scale = lcm(w.denominator,b.denominator)
    a,h = int(w*scale),int(b*scale)
    return {(x,y):y*scale+(x-y)*a+(h if min(x,y) else 0) for x,y in TYPES}


def ranked(z,values):
    top = max(values[k] for k in z)
    return tuple(k for k in z if values[k]==top)


def text(z):
    return '|'.join(str(a)+str(b) for a,b in z)


@lru_cache(maxsize=1)
def universe():
    zs = list(patterns())
    points = sorted(arrangement(),key=priority)
    signatures,grid = {},{}
    for p,sig in zip(points,direct(points,zs),strict=True):
        values = ranks(p)
        assert tuple(ranked(z,values) for z in zs)==sig
        grid[p] = signatures.setdefault(sig,len(signatures))
    reps = list(dict.fromkeys(grid.values()))
    params = [None]*len(reps)
    for p,i in grid.items():
        if params[i] is None:
            params[i] = p
    assert sorted(params,key=priority)==params
    winners = list(signatures)
    sizes = [len(zs),sum(len(set(z)) for z in zs),len(set(w for w,b in points)),
             len(points),len(signatures),sum(not b for w,b in params)]
    assert sizes==[109,315,49,653,274,25] and len(grid)==len(points)
    assert all((w,F(0)) in grid for w,_ in points)
    return zs,grid,params,winners


def tables():
    zs,grid,params,winners = universe()
    return dict(parameters=[dict(w=w,b=b,sid=i,representative=int(params[i]==(w,b)))
                            for (w,b),i in grid.items()],
                patterns=[dict(zid=j,Z=text(z),answers=len(z),types=len(set(z))) for j,z in enumerate(zs)],
                winners=[dict(sid=i,zid=j,winning=text(v),k=len(v))
                         for i,m in enumerate(winners) for j,v in enumerate(m)])
