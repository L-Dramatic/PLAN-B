"""No real records. Position pairs, degeneracies and public round trip."""
from itertools import combinations
from fractions import Fraction as F
from collections import Counter,defaultdict
from math import comb
from pathlib import Path
import tempfile
from domain import domain,H
from count import blind,joint,scores,moments,D
import alternate,prices,primal,optimize,tables,rebuild,ledger


def brute(pair,g,a,ws):
    left,right = pair[0],pair[a=='S']
    W = {i:(w.numerator,w.denominator-w.numerator) for i,w in ws.items()}
    counts = Counter()
    weights = {h:[0]*3 for h in H}
    exact = {(b,h,i):[0]*7 for h in H for i in W for b in (False,True)}
    for u in combinations(range(len(left)),4):
        first = [left[i] for i in u]
        x = Counter(t for t,d in first)
        h = ''.join(map(str,sorted(x.values(),reverse=True)))
        o = (840//list(x.values()).count(max(x.values()))) if x[g]==max(x.values()) else 0
        for v in combinations([j for j in range(len(right)) if a=='S' or j not in u],4):
            second = [right[j] for j in v]
            y = Counter(t for t,d in second)
            names = sorted(x.keys()|y.keys())
            z = tuple(sorted((x[k],y[k]) for k in names))
            ok = all(t not in ('','ERR','No') and d for t,d in first+second)
            counts[False,z,(x[g],y[g])] += 1
            if ok:
                counts[True,z,(x[g],y[g])] += 1
            weights[h][0] += 1
            weights[h][1] += sum(d for t,d in first)
            weights[h][2] += sum(d for t,d in second)
            for i,(l,r) in W.items():
                ranks = {k:l*x[k]+r*y[k] for k in names}
                top = max(ranks.values())
                new = 840//list(ranks.values()).count(top) if ranks.get(g)==top else 0
                for b in ([False,True] if ok else [False]):
                    row = exact[b,h,i]
                    row[0] += o
                    row[1] += new
                    row[2] += max(0,new-o)
                    row[3] += max(0,o-new)
                    row[4 if g in x else 5 if g in y else 6] += 1
    return weights,counts,exact


def toy():
    ws,policy = domain()
    cases = [('aaaaaaaa','aaaaaaaa','a'),('abcdefgh','ijklmnop','i'),
             ('aaaabbbb','bbbbaaaa','a'),('abcdaabb','cddcddaa','missing'),
             (['a','No','ERR','','a','a','b','c','d'],list('xxxxabbb'),'a'),
             ('aabbccddxy','xyzxyzab','b')]
    total = 0
    for j,(x,y,g) in enumerate(cases):
        pair = [[(t,(i+1)**2 if j!=4 or i else 0) for i,t in enumerate(side)] for side in (x,y)]
        raw = [tuple(zip(*side)) for side in pair]
        data = blind(pair)
        assert data==blind([list(reversed(side)) for side in pair])
        rename = lambda v:v if v in ('No','ERR','') else v+'!'
        swapped = [[(rename(t),d) for t,d in side] for side in pair]
        assert data==blind(swapped)
        for a in 'RS':
            weights,counts,exact = brute(pair,g,a,ws)
            assert weights==moments(data[a,False])
            total += sum(v[0] for v in weights.values())
            for b in [True,False]:
                marked = joint(pair,g,a,b,data[a,b])
                assert marked==joint(swapped,rename(g),a,b,data[a,b])
                assert marked=={(z,u):n for (k,z,u),n in counts.items() if k==b}
                s = scores(marked,(ws,policy))
                assert all(s[h,i]==exact[b,h,i] for h in H for i in ws)
                full,m,t = alternate.solve(raw,g,a,b,ws)
                assert full=={z:v[0] for z,v in data[a,b].items()} and m==marked and s==t
        # The only policy lookup is by observed state.
        def observe(v):
            h = ''.join(map(str,sorted(Counter(t for t,d in v[:4]).values(),reverse=True)))
            return 'ORSRO'[H.index(h)]
        assert observe(pair[0])==observe(pair[0][:4]+pair[0][4:][::-1])==observe(swapped[0])
    assert D['R']==comb(128,8)*comb(8,4)
    return total


def geometry():
    cases = [([3,0],[0,4],[1,1],[1,1],3),([1,2],[1,2],[1,1],[1,1],0),
             ([0,0],[0,0],[0,0],[1,1],0),([3,0],[0,4],[0,1],[1,0],3),
             ([3,0],[0,4],[0,0],[1,1],3),([3,0],[0,4],[1,1],[0,0],3),
             ([2,4,6,8,10],[1,2,3,4,5],[2,4,6,8,10],[1,2,3,4,5],0)]
    for r,s,a,b,v in cases:
        pair = [[(F(x),F(y)) for x,y in zip(c,g)] for c,g in [(a,r),(b,s)]]
        out = defaultdict(list)
        assert optimize.solve(pair,'toy',F(0),F(0),out)['U_pp']==100*v
    ws = {1:F(1,4),2:F(3,4),3:F(1,2)}
    assert tables.select(ws,{1:3,2:3,3:0})==2 and tables.select(ws,dict.fromkeys(ws,1))==3
    assert tables.select(ws,{1:1,2:0,3:0})==1
    # Independent, ex ante mixing can exploit non-equal individual budgets.
    pts = primal.policies([[(F(1),F(1))],[(F(3),F(2))]])
    b,curve = primal.single(pts,F(1))
    assert b==0
    mix = primal.blend(primal.hull(pts['Mix'],F(1)),F(2))
    assert primal.evaluate(pts['Mix'],mix)[2]==F(3,2)
    for u,j,c,l,v in [(0,1,1,1,'stop'),(F(1,2),F(1,4),1,1,'discuss'),(1,1,0,1,'pause'),(1,1,1,0,'pause')]:
        assert optimize.gate(dict(U_pp=u,J17_pp=j),dict(J17_pp=c),l)==v
    return len(cases)


def public():
    ws = domain()[0]
    rows = []
    for n in range(60):
        for a in 'RS':
            for h in H:
                for i,w in ws.items():
                    d = D[a]
                    m = d if h=='4' else 0
                    rows.append(dict(qid='toy%02d'%n,target='AH'[n%2],h=h,action=a,sid=i,w=w,D=d,
                        mass=m,first_work=m,extra=m,stop=0,correct=0,delta=0,plus=0,minus=0,
                        hit=0,new=0,miss=m,safe=m,safe_stop=0,safe_correct=0,clean=0))
    with tempfile.TemporaryDirectory(dir=ledger.P) as tmp:
        f = Path(tmp)/'ledger.csv'
        ledger.put(f,tables.csv_bytes(rows))
        try:
            ledger.put(f,b'corrupt')
        except FileExistsError:
            pass
        else:
            raise AssertionError('overwrite')
        results = optimize.compute(rows,ws)
        for k,t in results.items():
            ledger.put(f.with_name(k+'.csv'),tables.csv_bytes(t))
        assert rebuild.rebuild(Path(tmp))==results
        rows[0]['D'] += 1
        try:
            tables.validate(rows,ws)
        except AssertionError:
            return len(results)
        raise AssertionError('wrong denominator accepted')


def tests():
    return dict(toys=6,position_pairs=toy(),geometric_cases=geometry(),roundtrip=public(),guards='overwrite and denominator rejected')
