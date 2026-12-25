# PLAN-B 012 read-only math or pairing adapted for 013.
# Locked PLAN-B 011 vertex routines, used at r=5/2 only.
"""Exact clipping of the three-dimensional service polytope."""
from itertools import product
from fractions import Fraction as F
from functools import cache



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
