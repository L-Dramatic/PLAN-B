"""Independent encoded product, factor division, rank counts and transfer checks."""
from collections import defaultdict
from math import comb,lcm
from fractions import Fraction as F


def project(pair,clean):
    freq = {}
    for j,(labels,lengths) in enumerate(pair):
        for v,cost in zip(labels,lengths,strict=True):
            name = str(v)
            if clean and (not cost or name in {'','No','ERR'}):
                continue
            if name not in freq:
                freq[name] = [0,0]
            freq[name][j] += 1
    return freq


def product_map(freq):
    bins = {(0,0):{():1}}
    for a,b in reversed(list(freq.values())):
        # Descending capacity makes in-place updates independent of the current factor.
        for x,y in sorted(list(bins),key=sum,reverse=True):
            for i in range(min(4-x,a)+1):
                for j in range(min(4-y,b)+1):
                    if i+j==0:
                        continue
                    t = 5*i+j
                    coef = comb(a,i)*comb(b,j)
                    dest = bins.setdefault((x+i,y+j),{})
                    for z,mass in bins[x,y].items():
                        k = tuple(sorted((*z,t)))
                        dest[k] = dest.get(k,0)+mass*coef
    n,m = [sum(pair[j] for pair in freq.values()) for j in (0,1)]
    for u in range(5):
        for v in range(5):
            assert sum(bins.get((u,v),{}).values())==comb(n,u)*comb(m,v)
    return bins


def decode(z):
    return tuple(divmod(t,5) for t in z)


def divide(bins,gold_counts):
    x,y = gold_counts
    factor = {5*i+j:comb(x,i)*comb(y,j) for j in range(5) for i in range(5)}
    quotient,marked = {},{}
    for cap in sorted(bins,key=sum):
        for z,weight in bins[cap].items():
            residue = weight
            for t in set(z):
                j = z.index(t)
                v = factor[t]*quotient.get(z[:j]+z[j+1:],0)
                residue -= v
                if v and cap==(4,4):
                    marked[decode(z),divmod(t,5)] = v
            assert residue>=0
            quotient[z] = residue
            if residue and cap==(4,4):
                marked[decode(z),(0,0)] = residue
    return marked


def scores(marked,params):
    positive = [(z,g,mass) for (z,g),mass in marked.items() if any(g)]
    result = []
    for w,b in params:
        den = w.denominator*b.denominator
        wx,bonus = int(den*w),int(den*b)
        rank = {(i,j):wx*i+(den-wx)*j+bonus*(i*j>0) for i in range(5) for j in range(5)}
        val = 0
        for z,g,mass in positive:
            target = rank[g]
            ties = 0
            for t in z:
                if rank[t]>target:
                    break
                ties += rank[t]==target
            else:
                val += (840//ties)*mass
        result.append(val)
    return result


def solve(pair,gold,clean,params):
    freq = project(pair,clean)
    poly = product_map(freq)
    allz = {decode(z):m for table in poly.values() for z,m in table.items()}
    marked = divide(poly,freq.get(str(gold),(0,0)))
    hit = sum(v for (_,g),v in marked.items() if sum(g))
    return allz,marked,hit,scores(marked,params)


def pick(rows,params):
    totals = list(map(sum,zip(*rows,strict=True)))
    best = [None,None]
    for i,(w,b) in sorted(enumerate(params),key=lambda kv:(kv[1][1],abs(kv[1][0]-F(1,2)),1-kv[1][0])):
        for group in (0,1):
            if group==0 and b:
                continue
            if best[group] is None or totals[i]>totals[best[group]]:
                best[group] = i
    return tuple(best)


def verify(sets,params,locked,grid,scale):
    # Direct means with a fresh selector for each deletion.
    results = {}
    for deleted in ['all']+sorted(q for bucket in sets.values() for q in bucket):
        chosen = {}
        for c in ('A','H'):
            chosen[c] = pick([v[0] for q,v in sets[c].items() if q!=deleted],params)
            assert chosen[c]==locked[c].get(deleted,locked[c]['all'])
        points = []
        for s,t in [('H','A'),('A','H')]:
            lo,hi = chosen[s]
            b,p = chosen[t]
            mid = grid[params[hi][0],0]
            v = [pair for q,pair in sets[t].items() if q!=deleted]
            def diff(j,k,which=0):
                return F(100*sum(r[which][j]-r[which][k] for r in v),len(v)*scale)
            points.append((diff(p,b),diff(hi,lo),diff(hi,lo,1),diff(mid,lo),diff(hi,mid),diff(hi,b)))
        results[deleted] = points
    u,g,clean = [sum(p[i] for p in results['all'])/2 for i in range(3)]
    minimum = min((a[1]+b[1])/2 for q,(a,b) in results.items() if q!='all')
    gate = 0 if 2*u<1 else 2 if 4*g>=1 and min(clean,minimum,*(row[1] for row in results['all']))>0 else 1
    return results,gate
