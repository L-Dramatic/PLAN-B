"""Primary counting, training and grouped allocation. No gold interface."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import cache
from math import comb,prod
from store import check


def partitions(n,cap=8):
    if not n:
        yield ()
    for first in range(min(n,cap),0,-1):
        for tail in partitions(n-first,first):
            yield (first,)+tail


def shape(h):
    return '.'.join(map(str,h))


STATES = [shape(h) for h in partitions(8)]


@cache
def confidence(a,b):
    n = a+b+1
    return F(sum(comb(n,i) for i in range(a+1)),2**n)


def winner(seq):
    return Counter(seq).most_common(1)[0][0]


def baseline(seq,fees):
    assert len(seq)==len(fees)==32
    h = shape(sorted(Counter(seq[:8]).values(),reverse=True))
    ans = {str(n):[winner(seq[:n]),n,sum(fees[:n])] for n in (8,14,32)}
    c = Counter()
    for j,x in enumerate(seq,1):
        c[x] += 1
        if j>=2:
            best = c.most_common(2)
            if confidence(best[0][1],best[1][1] if len(best)>1 else 0)>F(19,20):
                ans['ASC'] = [best[0][0],j,sum(fees[:j])]
                break
    ans.setdefault('ASC',ans['32'])
    for start in range(0,32,5):
        window = seq[start:start+5]
        if len(set(window))==1:
            n = start+len(window)
            ans['ESC'] = [window[0],n,sum(fees[:n])]
            break
    ans.setdefault('ESC',ans['32'])
    return h,ans


def proxy(own,other):
    x,y,w = own['8'][0],own['32'][0],other['32'][0]
    return dict(S8=int(x==y),S32=1,D8=int(x==w),D32=int(y==w),dS=int(x!=y),dD=int(y==w)-int(x==w))


def prepare(rows):
    sums = defaultdict(lambda:defaultdict(lambda:[0,0,0]))
    folds = {}
    for r in rows:
        q = r['qid']
        check(folds.setdefault(q,r['fold'])==r['fold'],'fold')
        a = sums[q][r['h']]
        a[0] += 1
        a[1] += r['dS']
        a[2] += r['dD']
    return folds,sums


def fit(stats,held,omit=None):
    folds,sums = stats
    table = {s:[0,0,0,0] for s in STATES}
    for q,items in sums.items():
        if q==omit or folds[q]==held:
            continue
        for h,v in items.items():
            for j,x in enumerate(v):
                table[h][j] += x
            table[h][3] += 1
    n,s,d = (sum(x[k] for x in table.values()) for k in range(3))
    check(n>0,'empty training')
    result = {}
    for h,(count,a,b,questions) in table.items():
        v = tuple(map(int,h.split('.')))
        result[h] = dict(rows=count,questions=questions,sumS=a,sumD=b,fallback=int(not count),
                         den=count or n,numS=a if count else s,numD=b if count else d,
                         S=F(a,count) if count else F(s,n),D=F(b,count) if count else F(d,n),
                         M=-(v[0]-(v[1] if len(v)>1 else 0)),E=-prod(i**i for i in v))
    return result


def quota(scores):
    bins = defaultdict(list)
    for j,x in enumerate(scores):
        bins[x].append(j)
    left = F(len(scores),4)
    probs = [F()]*len(scores)
    for x in sorted(bins,reverse=True):
        ids = bins[x]
        take = min(left,len(ids))
        for j in ids:
            probs[j] = F(take,len(ids))
        left -= take
        if not left:
            return probs,(x,len(ids),take)
    raise ValueError('quota')


def actions(patterns,table):
    result = [dict(**table[h],pR=F(1,4)) for h in patterns]
    for k in 'SDME':
        ps,(edge,size,take) = quota([table[h][k] for h in patterns])
        check(sum(ps)==F(len(patterns),4),'quota',k)
        for dest,p,h in zip(result,ps,patterns):
            dest['p'+k] = p
            dest['edge'+k] = int(table[h][k]==edge)
            dest['tie'+k] = size
            dest['take'+k] = take
    return result


def plan(rows):
    stats = prepare(rows)
    qs = sorted(stats[0])
    return qs,{omit:[fit(stats,f,omit) for f in range(5)] for omit in [None]+qs}


def schedule(rows,tables):
    pilots = []
    for j in range(0,len(rows),40):
        batch = rows[j:j+40]
        check(len(set((r['fold'],r['seed'],r['side']) for r in batch))==1,'batch')
        pilots += actions([r['h'] for r in batch],tables[batch[0]['fold']])
    return pilots


def deletion(rows,qs,plans):
    """Exact compact stream. Each surviving row is S numerator,denominator,D numerator,denominator."""
    by_fold = [[] for _ in range(5)]
    for j in range(0,len(rows),40):
        part = rows[j:j+40]
        by_fold[part[0]['fold']].append([(r['qid'],r['h']) for r in part])
    cached = {}
    for omit in qs:
        output = bytearray()
        for f,batches in enumerate(by_fold):
            table = plans[omit][f]
            present = any(q==omit for q,_ in batches[0])
            tag = f,tuple(tuple(table[h][k] for h in STATES) for k in 'SD')
            if not present and tag in cached:
                output.extend(cached[tag])
                continue
            segment = bytearray()
            for batch in batches:
                hs = [h for q,h in batch if q!=omit]
                ps,pd = (quota([table[h][k] for h in hs])[0] for k in 'SD')
                for a,b in zip(ps,pd):
                    segment.extend((a.numerator,a.denominator,b.numerator,b.denominator))
            if not present:
                cached[tag] = segment
            output.extend(segment)
        check(len(output)==4*199*200,'deleted stream')
        yield omit,output
