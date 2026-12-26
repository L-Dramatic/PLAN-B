"""Unit-step reference and action-tree search. No interval or index formulas."""
from functools import cache
from collections import Counter
from math import comb


@cache
def passes(a,b):
    v = sum(comb(a+b+1,r) for r in range(a+1))
    return v*20>19*2**(a+b+1)


def stop(seq):
    if len(seq)<2:
        return False
    scores = sorted(Counter(seq).values(),reverse=True)+[0]
    return passes(scores[0],scores[1])


def best(x,p,L,h):
    known = [x[i] for i in range(h) if p[i]==L[i]]
    top = Counter(known).most_common(1)[0][0] if known else 'free'
    return [x[i] if p[i]==L[i] else top for i in range(h)]


def close(x,L,p,h):
    while h<len(x) and not stop(best(x,p,L,h)):
        h += 1
    return h


def run(x,L,mode='K'):
    if any(type(v)!=int or v<=0 for v in L):
        raise ValueError('nonpositive')
    m = len(x)
    p = [0]*m
    t = h = 0
    ends = [None]*m
    a = []
    tau = [0]*4
    B = 0
    event = True
    while True:
        if event:
            h = close(x,L,p,h)
            a.extend([t]*(h-len(a)))
            B = sum(p[:h])//20
        work = [i for i in range(h) if p[i]<L[i]][:4]
        if not work:
            assert h==m or stop(x[:h])
            assert all(not stop(x[:j]) for j in range(2,h))
            return dict(n=h,V=t,X=sum(p[h:]),ends=ends[:h],confirm=a,tau=tau,
                        winner=Counter(x[:h]).most_common(1)[0][0])
        if len(work)<4 and h<m and p[h]<L[h]:
            if mode=='K':
                # Charge worst possible final ledger by physically advancing all busy jobs.
                paid = p[:h]
                for i in work:
                    paid[i] += 1
                allow = 20*(p[h]+1)<=sum(paid)
            elif mode=='R':
                allow = p[h]<B
            else:
                allow = mode=='Q1'
            if allow:
                work.append(h)
        tau[len(work)-1] += 1
        t += 1
        event = False
        for i in work:
            p[i] += 1
            if p[i]==L[i]:
                ends[i] = t
                event = True


def search(x,L,stats):
    m = len(x)

    @cache
    def visit(p,h):
        h = close(x,L,p,h)
        active = [i for i in range(h) if p[i]<L[i]][:4]
        if not active:
            assert h==m or stop(x[:h])
            assert sum(p[h:])*20<=sum(p[:h])
            return 0
        nxt = list(p)
        for i in active:
            nxt[i] += 1
        value = visit(tuple(nxt),h)
        if len(active)<4 and h<m and p[h]<L[h]:
            # Explicit compatible completion at this history. The tail may finish too.
            tags = best(x,p,L,h)
            lengths = [L[i] if p[i]==L[i] else p[i]+1 for i in range(h)]
            assert next(j for j in range(2,h+1) if stop(tags[:j]))==h
            valid = 20*(p[h]+1)<=sum(lengths)
            assert valid==(20*(p[h]+1)<=sum(p[:h])+len(active))
            stats['allowed' if valid else 'denied'] += 1
            if valid:
                nxt[h] += 1
                value = min(value,visit(tuple(nxt),h))
        return 1+value
    result = visit((0,)*m,0)
    stats['states'] += visit.cache_info().currsize
    visit.cache_clear()
    return result
