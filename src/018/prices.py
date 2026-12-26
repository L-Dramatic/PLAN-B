"""All gains are proportions, all prices proportions per token."""
from fractions import Fraction as F
from itertools import product

Z = F(0)


def net(side,x):
    return [max(Z,g-c*x) for c,g in side]


def knot(side):
    return sorted({Z}|{g/c for c,g in side if c})


def inverse(side,t):
    xs = knot(side)
    for x in xs:
        if sum(net(side,x))==t:
            return x
    for a,b in zip(xs,xs[1:]):
        active = [(c,g) for c,g in side if g>c*a]
        p = (sum(g for c,g in active)-t)/sum(c for c,g in active)
        if a<p<b:
            return p
    raise ValueError('out of range')


def balance(pair):
    if any(c==0<g for side in pair for c,g in side):
        return []
    limit = min(sum(net(side,Z)) for side in pair)
    levels = {Z,limit}|{sum(net(side,p)) for side in pair for p in knot(side)}
    out = []
    for t in sorted(v for v in levels if v<=limit):
        x,y = (inverse(side,t) for side in pair)
        r,s = net(pair[0],x),net(pair[1],y)
        assert sum(r)==sum(s)==t
        out.append((t,x,y,sum(abs(a-b) for a,b in zip(r,s))/2))
    return out


def corners(side):
    return sorted({Z,*[v/k for k,v in side if k>0]})


def plane(pair,x,y):
    rows = [[max(Z,g-p*c) for c,g in side] for p,side in zip((x,y),pair)]
    a,b = map(sum,rows)
    return a,b,sum(max(u,v) for u,v in zip(*rows))-max(a,b)


def cross(pair,a,b):
    u,v,_ = plane(pair,*a)
    w,z,_ = plane(pair,*b)
    if (u-v)*(w-z)<0:
        r = (u-v)/(u-v-w+z)
        return tuple(m+(n-m)*r for m,n in zip(a,b))


def grid(pair):
    # The union of all rectangle edges, including singleton axes.
    X,Y = map(corners,pair)
    pts = set(product(X,Y))
    for x,y in list(pts):
        for line,i in ((X,0),(Y,1)):
            a = (x,y)
            j = line.index(a[i])
            if j:
                b = list(a)
                b[i] = line[j-1]
                p = cross(pair,a,b)
                if p:
                    pts.add(p)
    return [(*p,*plane(pair,*p)) for p in sorted(pts)]


def ray(pair,rho):
    xs = sorted(set(corners(pair[0]))|{k/rho for k in corners(pair[1])})
    add = set()
    for a,b in zip(xs,xs[1:]):
        p = cross(pair,(a,rho*a),(b,rho*b))
        if p:
            add.add(p[0])
    return [(x,*plane(pair,x,rho*x)) for x in sorted(set(xs)|add)]


def witness(pair,x,y):
    acts = []
    for (c,g),(d,h) in zip(*pair):
        values = [Z,g-c*x,h-d*y]
        acts.append('ORS'[values.index(max(values))])
    return ''.join(acts)
