"""Index recurrence, independent upper-tail test, no online state or clocks."""
from collections import Counter
from functools import cache


@cache
def hit(a,b):
    n = a+b+1
    size = term = 1
    for i in range(1,b+1):
        term = term*(n+1-i)//i
        size += term
    return 20*size < 2**n


def can_stop(tags,size):
    if size<2:
        return False
    top = [v for _,v in Counter(tags).most_common(2)]+[0,0]
    return hit(top[0]+size-len(tags),top[1])


def serial(labels):
    for n in range(1,len(labels)+1):
        prefix = labels[:n]
        if n==len(labels) or can_stop(prefix,n):
            return n,Counter(prefix).most_common(1)[0][0]


def solve(labels,lengths,unlimited=False):
    m = len(labels)
    assert len(lengths)==m
    n,winner = serial(labels)
    a,c,ledger = [],[],[]
    X = 0
    for j in range(min(n+1,m)):
        length = lengths[j]
        if type(length)!=int or length<1:
            raise ValueError('invalid service')
        prior = a[-1] if a else 0
        ordered = sorted(c)
        free = ordered[j-4] if j>=4 else 0
        s = max(prior,free)
        if j<n:
            for u in [prior]+[t for t in ordered if t>prior]:
                known = [labels[i] for i,finish in enumerate(c) if finish<=u]
                if not can_stop(known,j):
                    a.append(u)
                    break
            assert len(a)==j+1
            f = max(a[-1],free)
        else:
            f = ordered[-1]
        assert f>=s

        def q(t):
            if unlimited:
                return t-s
            service = sum(lengths[i]-max(0,end-t) for i,end in enumerate(c))
            return min(t-s,service//20)

        potential = q(f)
        if potential>=length:
            left,right = s,f
            while left<right:
                mid = (left+right)//2
                if q(mid)<length:
                    left = mid+1
                else:
                    right = mid
            end = left
        else:
            end = f+length-potential if j<n else None
        ledger.append([s,f,potential,end])
        if j<n:
            c.append(end)
        else:
            X = min(potential,length)
    V,W = max(c),sum(lengths[:n])
    return dict(n=n,winner=winner,W=W,confirm=a,ends=c,V=V,X=X,Z=4*V+W+X,ledger=ledger)
