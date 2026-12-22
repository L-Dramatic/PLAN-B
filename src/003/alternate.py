"""独立实现。对累积阶跃使用闭式差分系数，F 与 U 分两次卷积。"""
from math import factorial as fact, comb as choose
from fractions import Fraction as Q
from collections import Counter
from time import perf_counter
from itertools import permutations


def step(k,limit):
    # 1[h<=limit] 的第 k 阶前向差分在 0 处的值。
    if limit<0:
        return 0
    if k==0:
        return 1
    if limit>=k:
        return 0
    return (-1)**(k-limit)*choose(k-1,limit)


def spike(k,j):
    return (-1)**(k-j)*choose(k,j) if 0<=j<=k else 0


def polynomial(a,b,j,target,earlier,fixed):
    pieces = []
    delta = target-a-b
    for k in range(1+min(a,b)):
        weight = choose(b,k)*fact(a)//fact(a-k)
        if j is not None:
            same, tie = spike(k,j),0
        elif fixed:
            same,tie = step(k,(delta-int(earlier))//6),0
        else:
            same = step(k,(delta-1)//6)
            tie = spike(k,delta//6) if delta%6==0 else 0
        if same:
            pieces.append((k,0,weight*same))
        if tie:
            pieces.append((k,1,weight*tie))
    return pieces


def integrate(margins,idx,n,fixed):
    hits = Counter()
    x,y = margins[idx]
    for j in range(1+min(x,y)):
        threshold = x+y+6*j
        acc = {(0,0):1}
        for i,(a,b) in enumerate(margins):
            terms = polynomial(a,b,j if i==idx else None,threshold,i<idx,fixed)
            out = {}
            for (power,ties),coef in acc.items():
                for k,t,v in terms:
                    key = power+k,ties+t
                    out[key] = out.get(key,0)+v*coef
            acc = {k:v for k,v in out.items() if v!=0}
            if not acc:
                break
        for (degree,ties),coef in acc.items():
            hits[ties] += fact(n-degree)*coef
    if any(v<0 for v in hits.values()) or sum(hits.values())>fact(n):
        raise ArithmeticError('invalid independent count')
    value = sum((Q(c,t+1) for t,c in hits.items()),Q())/fact(n)
    return value,dict(hits)


class Independent:
    def __init__(self):
        self.cache = {}
        self.calls = Counter()
        self.seconds = Counter()

    def solve(self, parents,children,order,g):
        start = perf_counter()
        n = len(parents)
        ab = tuple((parents.count(k),children.count(k)) for k in order)
        kind = 'direct'
        answer = (Q(),Q(),{}, {})
        if g in order:
            i = order.index(g)
            lo = lambda a,b:a+b+6*max(a+b-n,0)
            hi = lambda a,b:a+b+6*min(a,b)
            others = ab[:i]+ab[i+1:]
            if all(hi(*v)<lo(*ab[i]) for v in others):
                answer = (Q(1),Q(1),{0:fact(n)},{0:fact(n)})
            elif all(lo(*v)<=hi(*ab[i]) for v in others):
                if (i,ab) not in self.cache:
                    kind = 'full'
                    u,h = integrate(ab,i,n,False)
                    f,v = integrate(ab,i,n,True)
                    self.cache[i,ab] = u,f,h,v
                else:
                    kind = 'cache'
                answer = self.cache[i,ab]
        self.calls[kind] += 1
        self.seconds[kind] += perf_counter()-start
        return answer


def brute(left,right):
    n = len(left)
    if n>7:
        raise ValueError('enumeration cap')
    labels = list(dict.fromkeys(x for pair in zip(left,right) for x in pair))
    c = Counter(left+right)
    h = Counter()
    wins = Counter()
    diag = Counter()
    for perm in permutations(range(n)):
        d = Counter(left[i] for i,j in enumerate(perm) if left[i]==right[j])
        diag.update(d)
        s = {x:c[x]+6*d[x] for x in labels}
        top = [x for x in labels if s[x]==max(s.values())]
        for x in top:
            h[x] += Q(1,len(top))
        wins[top[0]] += 1
    return {x:(Q(h[x],fact(n)),Q(wins[x],fact(n)),Q(diag[x],fact(n))) for x in labels}
