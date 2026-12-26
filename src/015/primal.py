"""Exact primal. One probability per equal-slope block, no deployment draw."""
from collections import defaultdict
from fractions import Fraction as F
from functools import cmp_to_key


def compare(x,y):
    a,b = x[1],y[1]
    return b[1]*a[0]-a[1]*b[0]


def blocks(stats):
    free = [k for k,(c,d) in stats.items() if not c and d>0]
    items = sorted([(k,v) for k,v in stats.items() if v[0]>0 and v[1]>0],key=cmp_to_key(compare))
    parts = []
    for key,(cost,gain) in items:
        if not parts or gain*parts[-1][0]!=cost*parts[-1][1]:
            parts.append([0,0,[]])
        parts[-1][0] += cost
        parts[-1][1] += gain
        parts[-1][2].append(key)
    return free,parts


def point(stats,plan,b):
    free,parts = plan
    probabilities = {k:F(1) for k in free}
    left = b
    gain = F(sum(stats[k][1] for k in free))
    for cost,value,keys in parts:
        if not left:
            break
        take = min(cost,left)
        p = F(take,cost)
        gain += p*value
        for k in keys:
            probabilities[k] = p
        left -= take
    return gain,b-left,probabilities


def solve(h,hu):
    total = sum(x[0] for x in h.values())
    assert total==sum(x[0] for x in hu.values())
    plans = [blocks(t) for t in (h,hu)]
    knots = {0,total}
    for _,groups in plans:
        b = 0
        for c,d,keys in groups:
            b += c
            knots.add(b)
    result = []
    for b in sorted(knots):
        a,x,p = point(h,plans[0],b)
        u,y,q = point(hu,plans[1],b)
        assert u>=a and 0<=x<=b and 0<=y<=b
        result.append([b,a,u,x,y])
    best = max(result,key=lambda z:z[2]-z[1])
    return result,best[0]


def tally(rows,mode='token'):
    data = {}
    for r in rows:
        key = r['h']+'_'+str(r['u'])
        t = data.setdefault(key,[0,0,0,0,0])
        t[0] += 1 if mode=='count' else r['c']
        t[1] += 0 if mode=='strict' and (r['tie4'] or r['tie32']) else r['d']
        t[2] += 1
        t[3] += r['y4']
        t[4] += r['C4']
    return data


def instance(data):
    h = defaultdict(lambda:[0,0])
    hu = {}
    for key,(c,d,n,y,t) in data.items():
        if n:
            hu[key] = [c,d]
            h[key[:4]][0] += c
            h[key[:4]][1] += d
    curve,b = solve(h,hu)
    N,Y,T = [sum(v[j] for v in data.values()) for j in (2,3,4)]
    best = next(z for z in curve if z[0]==b)
    return dict(N=N,Y=Y,T=T,curve=curve,b=b,M=100*(best[2]-best[1])/N)


def evaluate(rows):
    data = tally(rows)
    results = {'all':instance(data)}
    for key in ('A','B'):
        results[key] = instance(tally(r for r in rows if r['side']==key))
    for f in range(5):
        results['fold'+str(f)] = instance(tally(r for r in rows if r['fold']==f))
    qids = defaultdict(list)
    for r in rows:
        qids[r['qid']].append(r)
    for k,rr in sorted(qids.items()):
        t = tally(rr)
        rest = {i:[v-a for v,a in zip(item,t.get(i,[0]*5))] for i,item in data.items()}
        results['omit'+k] = instance(rest)
    for key in ('strict','count'):
        results[key] = instance(tally(rows,key))
    return results


if __name__=='__main__':
    from store import *
    guard('score')
    rows = []
    for _,_,name in chunks():
        for x in records(P/'repeat'/(name+'.csv')):
            rows.append({k:v if k in ('qid','h','h0','side') else int(v) for k,v in x.items()})
    results = evaluate(rows)
    assert len(results)==210
    save(P/'primal.json',results)
    seal('primal',[P/'primal.json'])
    print('Primal locked',now())
