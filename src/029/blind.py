"""Pure selectors on anonymous shuffled matrices, no experiment state or labels."""
from itertools import permutations,product
from fractions import Fraction as F
from math import lcm

I=tuple(range(4))
ROWS=tuple(permutations(I))
COLS=tuple(permutations(range(3)))
OPP=[tuple(j for j in I if i!=j) for i in I]
PERMS=[tuple(permutations(js)) for js in OPP]
SUB={'L':(0,),'Q':(1,),'W':(2,),'LQ':(0,1),'LW':(0,2),'QW':(1,2),'R':(0,1,2)}

def integers(mat):
    power=max(0,-min(v.as_tuple().exponent for x in mat for v in x))
    scale=10**power
    def exact(v):
        a,b=v.as_integer_ratio()
        assert scale%b==0
        return a*(scale//b)
    return scale,tuple(tuple(map(exact,x)) for x in mat)

def argmax(v):
    top=max(v)
    return tuple(i for i in I if v[i]==top)

def solve(x):
    raw=tuple(map(sum,x))
    p=[]
    b=[]
    for i,(a,d,e) in enumerate(OPP):
        r=raw[i]
        total=0
        for q,t in product(PERMS[i],repeat=2):
            u=x[a][0]+x[q[0]][1]+x[t[0]][2]
            v=x[d][0]+x[q[1]][1]+x[t[1]][2]
            w=x[e][0]+x[q[2]][1]+x[t[2]][2]
            if max(u,v,w)<=r:
                total+=12//(1+(u==r)+(v==r)+(w==r))
        p.append(total)
        credit=0
        for j,k,h in product(OPP[i],repeat=3):
            opp=x[j][0]+x[k][1]+x[h][2]
            credit+=(opp<r)+(opp<=r)
        b.append(credit)
    return raw,p,b,dict(P=argmax(list(zip(p,raw))),B=argmax(list(zip(b,raw))),R=argmax(raw))

def primary(mat,columns=False):
    scale,x=integers(mat)
    raw,p,b,wins=solve(x)
    for order in ROWS:
        test=solve(tuple(x[t] for t in order))
        for arm in ['P','B','R']:
            assert tuple(sorted(order[j] for j in test[3][arm]))==wins[arm]
    if columns:
        for perm in COLS:
            assert solve(tuple(tuple(r[j] for j in perm) for r in x))==(raw,p,b,wins)
    for k,sub in SUB.items():
        wins[k]=argmax([sum(r[j] for j in sub) for r in x])
    edges=[(j,i) for i in I for j in I if x[j]!=x[i] and all(u>=v for u,v in zip(x[j],x[i]))]
    for j,i in edges:
        assert raw[j]>raw[i] and p[j]>=p[i] and i not in wins['P']+wins['R']
    return dict(r=[str(F(v,scale)) for v in raw],p432=p,b54=b,w=wins,edges=sorted(edges))

def independent(mat):
    # Fresh rational scaling, independently permute all three sets of opponents.
    ratios=[[F(z) for z in row] for row in mat]
    den=lcm(*(z.denominator for row in ratios for z in row))
    vals=[[int(den*z) for z in row] for row in ratios]
    r=[a+b+c for a,b,c in vals]
    p=[]
    b=[]
    for fixed in range(4):
        rivals=[vals[j] for j in range(4) if j!=fixed]
        groups=[list(permutations(col)) for col in zip(*rivals)]
        hist=[0]*5
        b2=0
        n=0
        for a,q,w in product(*groups):
            n+=1
            scores=[r[fixed]]+[u+v+t for u,v,t in zip(a,q,w)]
            best=max(scores)
            hist[scores.count(best) if scores[0]==best else 0]+=1
            b2+=2 if scores[0]>scores[1] else int(scores[0]==scores[1])
            # Each column's multiset and target rank are invariant by construction.
            if a==tuple(z[0] for z in rivals) and q==tuple(z[1] for z in rivals) and w==tuple(z[2] for z in rivals):
                assert scores[1:]==[sum(z) for z in rivals]
        assert n==216
        value=sum(F(hist[k],k) for k in range(1,5))/216
        single=F(b2,432)
        assert (value*432).denominator==(single*54).denominator==1
        p.append(int(value*432))
        b.append(int(single*54))
        for col in range(3):
            pivot=vals[fixed][col]
            for rot in groups[col]:
                assert sorted(rot)==sorted(row[col] for row in rivals)
                assert (sum(z>pivot for z in rot),rot.count(pivot))==(
                    sum(row[col]>pivot for row in rivals),sum(row[col]==pivot for row in rivals))
        for common in permutations(rivals):
            assert sorted(sum(row) for row in common)==sorted(sum(row) for row in rivals)
    wins={}
    for k in ['L','Q','W','LQ','LW','QW','R','P','B']:
        def score(i):
            if k in ('P','B'):
                return (p if k=='P' else b)[i],r[i]
            return r[i] if k=='R' else sum(vals[i]['LQW'.index(c)] for c in k)
        wins[k]=tuple(i for i in range(4) if all(score(i)>=score(j) for j in range(4)))
    edges=[]
    for i,j in permutations(range(4),2):
        diff=[u-v for u,v in zip(vals[i],vals[j])]
        if min(diff)>=0 and max(diff)>0:
            edges.append((i,j))
    return dict(r=[str(F(z,den)) for z in r],p432=p,b54=b,w=wins,edges=edges)
