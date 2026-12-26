"""018 independent eight-then-split product, adapting 017 descending bins and factor division."""
from math import comb
from collections import Counter


def solve(raw,gold,branch,clean,ws):
    counts = {}
    for k,(names,lengths) in enumerate(raw):
        for x,d in zip(names,lengths,strict=True):
            x = str(x)
            if clean and (d==0 or x in {'No','ERR',''}):
                continue
            counts.setdefault(x,[0,0])[k] += 1

    def factor(v):
        n,m = v
        return {5*i+j:comb(n,i+j)*comb(i+j,i) if branch=='R' else comb(n,i)*comb(m,j)
                for j in range(5) for i in range(5)}

    bins = {(0,0):{():1}}
    for pair in reversed(list(counts.values())):
        for cap in sorted(bins,key=sum,reverse=True):
            for code,d in factor(pair).items():
                if not code or not d:
                    continue
                dest = (cap[0]+code//5,cap[1]+code%5)
                if max(dest)>4:
                    continue
                col = bins.setdefault(dest,{})
                for z,m in bins[cap].items():
                    k = tuple(sorted((*z,code)))
                    col[k] = col.get(k,0)+m*d
    n,p = [sum(v[k] for v in counts.values()) for k in (0,1)]
    for i in range(5):
        for j in range(5):
            expect = comb(n,i+j)*comb(i+j,i) if branch=='R' else comb(n,i)*comb(p,j)
            assert sum(bins.get((i,j),{}).values())==expect
    div = factor(counts.get(str(gold),(0,0)))
    q,marked,full = {},{},{}
    for cap in sorted(bins,key=sum):
        for z,m in bins[cap].items():
            key = tuple(divmod(t,5) for t in z)
            full[key] = m
            for t in set(z):
                i = z.index(t)
                part = div[t]*q.get(z[:i]+z[i+1:],0)
                m -= part
                if cap==(4,4) and part:
                    marked[key,divmod(t,5)] = part
            assert m>=0
            q[z] = m
            if cap==(4,4) and m:
                marked[key,(0,0)] = m
    result = {}
    for sid,w in ws.items():
        rank = {divmod(t,5):w.numerator*(t//5)+(w.denominator-w.numerator)*(t%5) for t in range(25)}
        for h in ('4','31','22','211','1111'):
            result[h,sid] = [0]*7
        for (z,g),m in marked.items():
            h = ''.join(str(u) for u,v in reversed(z) if u)
            row = result[h,sid]
            row[4 if g[0]>0 else 6 if g[1]==0 else 5] += m
            if not any(g):
                continue
            old = 0 if any(x>g[0] for x,y in z) else 840//sum(x==g[0] for x,y in z)
            new = 0 if any(rank[t]>rank[g] for t in z) else 840//sum(rank[t]==rank[g] for t in z)
            row[0] += m*old
            row[1] += m*new
            row[2 if new>old else 3] += m*abs(new-old)
    return full,marked,result
