"""Independent exact vertices of the feasible G,F,Q probability simplex."""
from itertools import combinations
from fractions import Fraction as F

ORDER = ('G','F','Q','GF','GQ','FQ')


def det(a,b,c):
    return (a[0]*(b[1]*c[2]-c[1]*b[2])-a[1]*(b[0]*c[2]-c[0]*b[2])
            +a[2]*(b[0]*c[1]-c[0]*b[1]))


def vertices(costs,cap):
    bounds = [(1,0,0,0),(0,1,0,0),(0,0,1,0),(*costs,cap)]
    out = {}
    for i,j in combinations(bounds,2):
        system = [(1,1,1,1),i,j]
        cols = list(zip(*system))
        denom = det(*cols[:3])
        if not denom:
            continue
        def weight(k):
            args = cols[:3]
            args[k] = cols[3]
            return F(det(*args),denom)
        w = tuple(map(weight,range(3)))
        if min(w)<0 or sum(x*y for x,y in zip(w,costs))>cap:
            continue
        assert sum(w)==1
        name = ''.join(k for k,v in zip('GFQ',w) if v)
        assert out.setdefault(name,w)==w
    return {name:out[name] for name in ORDER if name in out}


def optimize(group):
    xs = [group[k+'_X'] for k in 'GFQ']
    zs = [group[k+'_Z'] for k in 'GFQ']
    cap = group['R_X']
    candidates = []
    for name,w in vertices(xs,cap).items():
        x = sum(a*b for a,b in zip(xs,w))
        z = sum(a*b for a,b in zip(zs,w))
        candidates.append(dict(point=name,pG=w[0],pF=w[1],pQ=w[2],Z=z,X=x,slack=cap-x))
    key = lambda t:(t['Z'],ORDER.index(t['point']))
    return candidates,min(candidates,key=key),min((t for t in candidates if t['pF']==0),key=key)
