"""Independent LP price certificates, independent regrouping of sealed scored paths."""
from fractions import Fraction as Q
from collections import defaultdict


def lines(values):
    pairs = list(values)
    prices = {Q(0)}|{Q(g,x) for x,g in pairs if g>0 and x>0}
    knots,certificates = set(),[]
    for v in prices:
        p,q = v.numerator,v.denominator
        intercept = sum(max(0,q*g-p*x) for x,g in pairs)
        certificates.append((p,q,intercept))
        # Total paid by states strictly above this supporting price.
        knots.add(sum(x for x,g in pairs if g*q>x*p))
    return certificates,knots


def optimum(lines,b):
    nom,den = None,1
    for p,q,r in lines:
        n = b*p+r
        if nom is None or nom*q>den*n:
            nom,den = n,q
    return Q(nom,den)


def solve(h,hu):
    first,ka = lines(h.values())
    second,kb = lines(hu.values())
    stop = sum(c for c,g in hu.values())
    assert stop==sum(c for c,g in h.values())
    values = []
    for b in sorted(ka|kb|{0,stop}):
        one = optimum(first,b)
        two = optimum(second,b)
        assert two>=one
        values.append([b,one,two])
    return values,min(values,key=lambda x:(x[1]-x[2],x[0]))[0]


def group():
    return defaultdict(lambda:[0,0])


def add(t,r,mode):
    amount = r['c'] if mode!='count' else 1
    change = r['y32']-r['y4']
    if mode=='strict' and r['tie4']+r['tie32']:
        change = 0
    for label in (r['h'],(r['h'],r['u'])):
        t[label][0] += amount
        t[label][1] += change
    t[None][0] += r['C4']
    t[None][1] += r['y4']
    t[0][0] += 1


def result(t):
    n = t[0][0]
    cost,y = t[None]
    values,b = solve({k:v for k,v in t.items() if type(k)==str},
                     {k:v for k,v in t.items() if type(k)==tuple})
    M = max(Q(100,n)*(v-u) for _,u,v in values)
    return dict(N=n,T=cost,Y=y,curve=values,b=b,M=M)


def evaluate(rows):
    sums = defaultdict(group)
    by = defaultdict(group)
    for r in rows:
        for k in ['all',r['side'],'fold%d'%r['fold'],'strict','count']:
            add(sums[k],r,k)
        add(by[r['qid']],r,'all')
    for key,z in sorted(by.items()):
        t = sums['omit'+key]
        for k,(v,w) in sums['all'].items():
            u,g = z.get(k,(0,0))
            t[k] = [v-u,w-g]
    return {k:result(t) for k,t in sums.items()}


if __name__=='__main__':
    from store import *
    import gzip
    guard('primal')
    def raw():
        for _,_,name in chunks():
            with gzip.open(P/(name+'.score.gz')) as file:
                for line in file:
                    yield json.loads(line)[2]
    # No primal weights or knots are decoded here.
    results = evaluate(raw())
    assert len(results)==210
    save(P/'dual.json',results)
    seal('dual',[P/'dual.json'])
    print('Dual locked',now())
