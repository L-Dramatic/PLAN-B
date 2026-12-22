"""标签位置排列的精确容斥计数。主实现同时累计平票人数和更早并列者。"""
from collections import defaultdict, Counter
from fractions import Fraction
from math import comb, factorial
from time import perf_counter


def count(n, pairs, target):
    hist = defaultdict(int)
    pg,rg = pairs[target]
    for j in range(max(0,pg+rg-n),min(pg,rg)+1):
        s = pg+rg+6*j
        acc = {(0,0,False):1}
        for pos,(p,r) in enumerate(pairs):
            if pos!=target and p+r>s:
                acc = {}
                break
            if pos!=target and p+r+6*min(p,r)<s:
                continue
            f = defaultdict(int)
            for k in range(min(p,r)+1):
                base = comb(p,k)*comb(r,k)*factorial(k)
                for h in range(k+1):
                    if pos==target and h!=j:
                        continue
                    if pos!=target and p+r+6*h>s:
                        continue
                    tie = int(pos!=target and p+r+6*h==s)
                    f[k,tie,bool(tie and pos<target)] += base*comb(k,h)*(-1)**(k-h)
            new = defaultdict(int)
            for (k,t,b),value in f.items():
                if value:
                    for (l,u,e),other in acc.items():
                        new[k+l,t+u,b or e] += value*other
            acc = {k:v for k,v in new.items() if v}
        for (k,t,b),v in acc.items():
            hist[t,b] += v*factorial(n-k)
    if min(hist.values(),default=0)<0 or sum(hist.values())>factorial(n):
        raise ArithmeticError('invalid permutation counts')
    return [(t,b,v) for (t,b),v in sorted(hist.items()) if v]


class Exact:
    def __init__(self):
        self.memo = {}
        self.calls = Counter()
        self.seconds = Counter()

    def solve(self, labels, p, r, gold):
        start = perf_counter()
        n = sum(p.values())
        pairs = tuple((p[x],r[x]) for x in labels)
        den = factorial(n)
        mode = 'direct'
        if gold not in labels:
            hist = []
        else:
            index = labels.index(gold)
            key = (pairs,index)
            low = [a+b+6*max(0,a+b-n) for a,b in pairs]
            high = [a+b+6*min(a,b) for a,b in pairs]
            if low[index]>max((x for i,x in enumerate(high) if i!=index),default=-1):
                hist = [(0,False,den)]
            elif high[index]<max(low):
                hist = []
            elif key in self.memo:
                mode = 'cache'
                hist = self.memo[key]
            else:
                mode = 'full'
                hist = self.memo[key] = count(n,pairs,index)
        u = sum((Fraction(v,(1+t)*den) for t,b,v in hist),Fraction())
        f = Fraction(sum(v for t,b,v in hist if not b),den)
        self.calls[mode] += 1
        self.seconds[mode] += perf_counter()-start
        return u,f,hist
