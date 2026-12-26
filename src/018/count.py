"""018 joint count and two token moments, adapting 017 tuple convolution."""
from collections import Counter,defaultdict
from math import comb as C
from functools import cache
from domain import state,H
from fractions import Fraction as F

N = C(128,4)
D = dict(R=N*C(124,4),S=N*N)
assert D['R']==C(128,8)*70


def groups(pair,a,safe):
    f = defaultdict(lambda:[0]*4)
    for k,side in enumerate((pair[0],pair[a=='S'])):
        for label,d in side:
            if not safe or (d and label not in ('No','ERR','')):
                f[label][k] += 1
                f[label][k+2] += d
    return dict(sorted(f.items()))


@cache
def cap(z):
    return sum(x for x,y in z),sum(y for x,y in z)


@cache
def extend(z,i,j):
    return tuple(sorted(z+((i,j),))) if i+j else z


def terms(v,a):
    n,m,L,K = v
    for i in range(min(n,4)+1):
        b = m-i if a=='R' else m
        for j in range(min(b,4)+1):
            d = C(n,i)*C(b,j)
            assert d*i*L%(n or 1)==d*j*K%(m or 1)==0
            yield i,j,d,d*i*L//(n or 1),d*j*K//(m or 1)


def step(cur,v,a,marked=None):
    nxt = defaultdict(lambda:[0,0,0])
    opts = list(terms(v,a))
    for z,(M,W,V) in cur.items():
        r,s = cap(z)
        for i,j,d,u,b in opts:
            if r+i>4 or s+j>4:
                continue
            key = extend(z,i,j)
            row = nxt[key]
            row[0] += M*d
            row[1] += W*d+M*u
            row[2] += V*d+M*b
            if marked is not None and (r+i,s+j)==(4,4):
                marked[key,(i,j)] += M*d
    return dict(nxt)


def poly(f,a):
    cur = {():[1,0,0]}
    for v in f.values():
        cur = step(cur,v,a)
    n,m = (sum(v[k] for v in f.values()) for k in (0,1))
    totals = Counter()
    for z,row in cur.items():
        totals[cap(z)] += row[0]
    for i in range(5):
        for j in range(5):
            assert totals[i,j]==(C(n,i)*C(m-i if a=='R' else m,j) if i<=n else 0)
    return cur


def moments(cur):
    b = {h:[0]*3 for h in H}
    for z,v in cur.items():
        if cap(z)==(4,4):
            row = b[state(z)]
            for j in range(3):
                row[j] += v[j]
    return b


def first(side):
    # Separate 4-subset integral, sum inclusion contributions of individual positions.
    lengths = defaultdict(list)
    for name,d in side:
        lengths[name].append(d)
    cur = {():[1,0]}
    for ds in lengths.values():
        new = defaultdict(lambda:[0,0])
        for h,(m,c) in cur.items():
            for i in range(min(4-sum(h),len(ds))+1):
                k = tuple(sorted(h+(i,),reverse=True)) if i else h
                t = C(len(ds),i)
                new[k][0] += m*t
                new[k][1] += c*t+(m*C(len(ds)-1,i-1)*sum(ds) if i else 0)
        cur = new
    return {h:cur.get(tuple(map(int,h)),[0,0]) for h in H}


def blind(pair):
    data = {}
    front = first(pair[0])
    n,m = map(len,pair)
    L,K = [sum(d for _,d in side) for side in pair]
    assert sum(t for t,c in front.values())==C(n,4)
    for a in 'RS':
        for safe in (False,True):
            b = data[a,safe] = poly(groups(pair,a,safe),a)
            if safe:
                continue
            stats = moments(b)
            second = C(n-4 if a=='R' else m,4)
            for h,(t,c) in front.items():
                mass,w,v = stats[h]
                assert (mass,w)==(t*second,c*second)
                assert v==(F(4*(mass*L-w),n-4) if a=='R' else F(4*mass*K,m))
            assert sum(v for t,w,v in stats.values())==C(n,4)*second*(F(4*L,n) if a=='R' else F(4*K,m))
    return data


def joint(pair,g,a,safe,b):
    f = groups(pair,a,safe)
    factor = f.pop(g,[0]*4)
    table = Counter()
    assert step(poly(f,a),factor,a,table)==b
    return table


def scores(table,policy):
    ws,win = policy
    out = {(h,i):[0]*7 for h in H for i in ws}
    for (z,g),m in table.items():
        h = state(z)
        high = max(x for x,y in z)
        o = 840//sum(x==high for x,y in z) if g[0]==high else 0
        for i,top in win[z].items():
            y = 840//len(top) if g in top else 0
            row = out[h,i]
            row[0] += m*o
            row[1] += m*y
            row[2] += m*max(y-o,0)
            row[3] += m*max(o-y,0)
            row[4 if g[0] else 5 if g[1] else 6] += m
    return out
