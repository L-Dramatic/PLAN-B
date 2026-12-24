"""Exact clipping of the three-dimensional service polytope."""
from itertools import product
from fractions import Fraction as F
from functools import cache
from math import lcm

RATES = (1,2,F(5,2),3,4)
EX = (F(1),F(4,3),F(3,2),F(8,5))


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


@cache
def vertices(r):
    cap = F(4,r)
    box = {}
    for bits in product(range(2),repeat=3):
        v = [F(1)]
        for k,b in enumerate(bits,1):
            v.append(v[-1]*F(k+b,k))
        box[bits] = tuple(v)
    out = {v for v in box.values() if v[-1]<=cap}
    edges = 0
    for key,u in box.items():
        for j,b in enumerate(key):
            if not b:
                edges += 1
                v = box[key[:j]+(1,)+key[j+1:]]
                if u[-1]<cap<v[-1]:
                    t = (cap-u[-1])/(v[-1]-u[-1])
                    out.add(tuple(x+t*(y-x) for x,y in zip(u,v)))
    assert edges==12
    return sorted(out)


def worst(p,q,r):
    if not any(p):
        return 'NA','NA'
    return min((1-dot(q,v)/dot(p,v),v) for v in vertices(r))


def differences(p,q):
    delta = [x-y for x,y in zip(p,q)]
    d = []
    for i,x in enumerate(delta,1):
        d.append(i*x+(d[-1] if d else 0))
    assert d[3]==0
    for f in [*vertices(1),EX]:
        v = [a/k for k,a in enumerate(f,1)]
        assert dot(delta,f)==dot(d[:3],[x-y for x,y in zip(v,v[1:])])
    losses = [dot(delta,f) for f in vertices(1)]
    assert (min(d)<0)==(min(losses)<0)
    return d[:3],dot(delta,[30,40,45,48]),min(losses)
