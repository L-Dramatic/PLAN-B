"""Labeled match counts by binomial inversion and deletion of a marked edge."""
from math import comb, factorial
from functools import lru_cache

FACT = tuple(map(factorial,range(204)))


@lru_cache(4096)
def rectangle(a,b):
    return tuple(comb(a,i)*comb(b,i)*FACT[i] for i in range(a+1))


@lru_cache(20000)
def hits(n,m,blocks):
    if m<0 or m>n or sum(a for a,b in blocks)<m:
        return 0
    poly = [1]
    for a,b in blocks:
        q = rectangle(a,b)
        if len(poly)==1:
            poly = q
            continue
        out = [0]*(len(poly)+a)
        for i,u in enumerate(poly):
            for j,v in enumerate(q):
                out[i+j] += u*v
        poly = out
    return sum((1 if (k-m)%2==0 else -1)*comb(k,m)*FACT[n-k]*poly[k]
               for k in range(m,len(poly)))


def conditional(p,r,m):
    n = sum(p)
    assert n==sum(r) and n<=203
    pairs = [(min(x,y),max(x,y)) for x,y in zip(p,r,strict=True)]
    blocks = tuple(sorted(k for k in pairs if k[0]))
    h = hits(n,m,blocks)
    values = {}
    if m and h:
        for a,b in set(blocks):
            rest = list(blocks)
            rest.remove((a,b))
            if a>1:
                rest.append((a-1,b-1))
            values[a,b] = a*b*hits(n-1,m-1,tuple(sorted(rest)))
    return h,[values.get(k,0) for k in pairs]


def marginal(p,r):
    n = sum(p)
    return [n*(a+b)+6*a*b for a,b in zip(p,r,strict=True)]


def decide(p,r,d):
    m = sum(d)
    h,num = conditional(p,r,m)
    assert h>0 and sum(num)==m*h
    assert all(0<=c<=min(a,b) and 0<=v<=min(a,b)*h for a,b,c,v in zip(p,r,d,num,strict=True))
    l = [a+b for a,b in zip(p,r)]
    scores = dict(L=l,E=marginal(p,r),Z=[h*c+6*v for c,v in zip(l,num)],C=[c+6*v for c,v in zip(l,d)])
    top = {}
    for k,values in scores.items():
        high = max(values,default=0)
        top[k] = [i for i,x in enumerate(values) if x==high]
    return h,num,scores,top
