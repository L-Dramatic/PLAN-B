"""Independent convexification by deterministic policy enumeration."""
from fractions import Fraction as F
from itertools import product

Z = F(0)


def policy(pair,code):
    r,s,v = Z,Z,Z
    for h,k in enumerate(code):
        if k=='R':
            c,g = pair[0][h]
            r += c
            v += g
        if k=='S':
            c,g = pair[1][h]
            s += c
            v += g
    return r,s,v


def policies(pair):
    n = len(pair[0])
    def enum(alphabet):
        return {s:policy(pair,s) for s in map(''.join,product(alphabet,repeat=n))}
    r,s = enum('OR'),enum('OS')
    return dict(R=r,S=s,Mix={**r,**s},M=enum('ORS'))


def hull(points,rho):
    top = {}
    for code,(r,s,v) in points.items():
        t = r+rho*s
        if t not in top or top[t][0]<v:
            top[t] = v,code
    h = []
    for x,(y,k) in sorted(top.items()):
        if h and h[-1][1]>=y:
            continue
        while len(h)>=2:
            a,b,_ = h[-2]
            c,d,_ = h[-1]
            if (d-b)*(x-c)>(y-d)*(c-a):
                break
            h.pop()
        h.append((x,y,k))
    assert h[0][0]==0
    return h


def blend(h,b):
    assert b>=0
    for i,(x,y,k) in enumerate(h):
        if x==b:
            return [(k,F(1))]
        if x>b:
            p,q,j = h[i-1]
            return [(j,(x-b)/(x-p)),(k,(b-p)/(x-p))]
    return [(h[-1][2],F(1))]


def evaluate(points,weights):
    assert sum(f for k,f in weights)==1 and all(f>=0 for k,f in weights)
    return tuple(sum(f*points[k][i] for k,f in weights) for i in range(3))


def two(sets,br,bs):
    # Optimize the perspective of the two single-source frontiers.
    R,S = [hull(sets[k],F(1)) for k in 'RS']
    alpha = {Z,F(1)}|{br/x for x,_,_ in R if x>=br and x}|{1-bs/y for y,_,_ in S if y>=bs and y}
    out = []
    for a in sorted(alpha):
        weights = []
        for tag,h,b,u in [('R',R,br,a),('S',S,bs,1-a)]:
            if u:
                weights.extend((tag,k,u*f) for k,f in blend(h,b/u))
        r,s,v = evaluate(sets['Mix'],[(k,f) for tag,k,f in weights])
        assert r<=br and s<=bs
        out.append((a,r,s,v,weights))
    return max(out,key=lambda t:t[3]),out


def single(sets,rho):
    boundaries = {k:hull(points,rho) for k,points in sets.items()}
    result = {}
    for b in sorted({x for h in boundaries.values() for x,_,_ in h}):
        row = {}
        for k,h in boundaries.items():
            weights = blend(h,b)
            r,s,v = evaluate(sets[k],weights)
            assert r+rho*s<=b
            row[k] = r,s,v,weights
        assert row['M'][2]>=row['Mix'][2]>=max(row['R'][2],row['S'][2])
        result[b] = row
    b = max(result,key=lambda b:result[b]['M'][2]-result[b]['Mix'][2])
    return b,result
