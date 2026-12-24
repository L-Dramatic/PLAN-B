"""Independent sorting, complementary training counts, direct strict/equal probability."""
from collections import defaultdict,Counter
from fractions import Fraction as Q
from functools import cache
from math import prod,lcm
from store import check

UNIT = 4*lcm(*range(1,41))


@cache
def tail(a,b):
    # Upper half of beta tail by recurrence on binomial coefficients.
    n = a+b+1
    c = 1
    s = 0
    for j in range(b+1):
        s += c
        c = c*(n-j)//(j+1)
    return Q(2**n-s,2**n)


def rank(xs):
    first = {}
    votes = defaultdict(int)
    for i,v in enumerate(xs):
        first.setdefault(v,i)
        votes[v] += 1
    ids = sorted(votes,key=lambda k:(-votes[k],first[k]))
    return ids[0],[votes[k] for k in ids]


def evaluate(xs,lens):
    trace = {}
    for k in [32,14,8]:
        win,freq = rank(xs[:k])
        trace[str(k)] = [win,k,sum(lens[:k])]
    h = '.'.join(map(str,freq))
    for n in range(2,33):
        win,v = rank(xs[:n])
        if n==32 or tail(v[0],(v+[0])[1])>Q(95,100):
            trace['ASC'] = [win,n,sum(lens[:n])]
            break
    trace['ESC'] = trace['32']
    start = 0
    for end in (5,10,15,20,25,30,32):
        if all(x==xs[end-1] for x in xs[start:end]):
            trace['ESC'] = [xs[end-1],end,sum(lens[:end])]
            break
        start = end
    return trace,h


def prep(rows):
    pools = defaultdict(Counter)
    for r in rows:
        h,f,q = r['h'],r['fold'],r['qid']
        for loc in ('all',f,q):
            a = pools[loc]
            a[h,'n'] += 1
            a[h,'S'] += r['dS']
            a[h,'D'] += r['dD']
    for q in [x for x in pools if isinstance(x,str) and x!='all']:
        fold = next(r['fold'] for r in rows if r['qid']==q)
        for h,k in list(pools[q]):
            if k=='n':
                for loc in ('all',fold,q):
                    pools[loc][h,'support'] += 1
    return pools


def fitted(pools,f,sub,keys):
    counts = {}
    for h in keys:
        counts[h] = [pools['all'][h,k]-pools[f][h,k]-(pools[sub][h,k] if sub else 0)
                     for k in ('n','S','D','support')]
    n,s,d,_ = map(sum,zip(*counts.values()))
    out = {}
    for h,(m,u,v,t) in counts.items():
        z = [int(i) for i in h.split('.')]
        a,b,c = (m,u,v) if m else (n,s,d)
        out[h] = dict(rows=m,questions=t,sumS=u,sumD=v,fallback=int(m==0),den=a,numS=b,numD=c,
                      S=Q(b,a),D=Q(c,a),M=(z+[0])[1]-z[0],E=-prod(k for k in z for _ in range(k)))
    return out


def priority(table,method):
    levels = sorted({v[method] for v in table.values()},reverse=True)
    return {h:levels.index(a[method]) for h,a in table.items()}


def direct(ranks):
    freq = Counter(ranks)
    better = {x:sum(n for k,n in freq.items() if k<x) for x in freq}
    cap = len(ranks)
    quota = {k:Q(min(4*m,max(0,cap-4*better[k])),4*m) for k,m in freq.items()}
    edge, = [k for k,n in freq.items() if 4*better[k]<cap<=4*(better[k]+n)]
    return [quota[x] for x in ranks],edge,freq[edge],Q(cap,4)-better[edge]


def omitted(rows,plans,qs):
    """Rank groups are sufficient. Reuse only identical rank maps and unchanged batches."""
    bands = []
    for j in range(0,len(rows),8000):
        bands.append([(x['qid'],x['h'],x['dg']) for x in rows[j:j+8000]])
    memo = {}
    for q in qs:
        raw = bytearray()
        net = 0
        for f,band in enumerate(bands):
            table = plans[q][f]
            maps = [priority(table,k) for k in 'SD']
            signature = (f,tuple(tuple(sorted(v.items())) for v in maps))
            removed = q in [v[0] for v in band[:40]]
            if not removed and signature in memo:
                buf,amount = memo[signature]
            else:
                buf = bytearray()
                amount = 0
                for j in range(0,8000,40):
                    batch = [z for z in band[j:j+40] if z[0]!=q]
                    sa,da = (direct([mp[h] for _,h,_ in batch])[0] for mp in maps)
                    for (_,_,delta),s,d in zip(batch,sa,da):
                        buf.extend((s.numerator,s.denominator,d.numerator,d.denominator))
                        if delta:
                            amount += (units(d)-units(s))*delta
                if not removed:
                    memo[signature] = buf,amount
            raw.extend(buf)
            net += amount
        yield q,raw,Q(net,UNIT*398)


def units(p):
    assert UNIT%p.denominator==0
    return p.numerator*(UNIT//p.denominator)
