"""Independent integer evaluation by marked derivatives and reverse convolution."""
from functools import lru_cache
from math import factorial,comb


@lru_cache(8192)
def coefficients(a,b):
    v = [1]
    for j in range(min(a,b)):
        v.append(v[-1]*(a-j)*(b-j)//(j+1))
    return tuple(v)


@lru_cache(10000)
def marked(n,m,rects):
    stack = []
    f = [1]
    for a,b in rects:
        terms = coefficients(a,b)
        stack.append((f,terms))
        h = [0]*(len(f)+len(terms)-1)
        for j,factor in enumerate(terms):
            for i,old in enumerate(f):
                h[i+j] += factor*old
        f = h
    signs = [0]*len(f)
    for k in range(m,len(f)):
        signs[k] = (-1)**(k-m)*factorial(n-k)
    count = sum(signs[k]*comb(k,m)*f[k] for k in range(m,len(f)))
    if m==0 or count==0:
        return count,(0,)*len(rects)
    w = [0 if k<m else comb(k-1,m-1)*signs[k] for k in range(len(f))]
    deriv = []
    for prefix,terms in reversed(stack):
        next_w = [0]*len(prefix)
        total = 0
        for j,t in enumerate(terms):
            for i,c in enumerate(prefix):
                v = w[i+j]*t
                next_w[i] += v
                total += j*c*v
        w = next_w
        deriv.append(total)
    return count,tuple(reversed(deriv))


def compute(left,right,m):
    order = sorted((min(a,b),max(a,b),k) for k,(a,b) in enumerate(zip(left,right,strict=True)) if a and b)
    count,parts = marked(sum(right),m,tuple((a,b) for a,b,k in order))
    answer = [0]*len(right)
    for (_,_,k),v in zip(order,parts,strict=True):
        answer[k] = v
    return count,answer


def rank(left,right,actual):
    n = sum(right)
    total = sum(actual)
    h,counts = compute(left,right,total)
    assert h>=1 and sum(counts)==total*h and n==sum(left)
    values = {k:[] for k in 'CZEL'}
    for a,b,d,v in zip(left,right,actual,counts,strict=True):
        assert 0<=d<=min(a,b) and 0<=v<=min(a,b)*h
        values['C'].append(a-d+b-d+8*d)
        values['Z'].append(a*h+b*h+6*v)
        values['E'].append(a*n+b*n+6*a*b)
        values['L'].append(a+b)
    sets = {}
    for k,col in values.items():
        ids = sorted(range(len(col)),key=col.__getitem__,reverse=True)
        sets[k] = [i for i in ids if col[i]==col[ids[0]]]
    return h,counts,values,sets
