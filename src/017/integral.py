"""Position-subset convolution with a marked answer added last."""
from collections import Counter
from math import comb
from functools import lru_cache
from itertools import product

ABSENT = (0,0)
D = comb(128,4)**2
Q = 840*D


def frequency(rows,clean):
    a,b = (Counter(s for s,d in side if not clean or (s not in ('No','ERR','') and d>0))
           for side in rows)
    return {s:(a[s],b[s]) for s in sorted(a.keys()|b.keys())}


@lru_cache(maxsize=None)
def capacity(z):
    return sum(x for x,y in z),sum(y for x,y in z)


@lru_cache(maxsize=None)
def extend(z,t):
    return tuple(sorted(z+(t,))) if t!=ABSENT else z


@lru_cache(maxsize=None)
def terms(a,b):
    return [(i,j,comb(a,i)*comb(b,j)) for i in range(min(a,4)+1) for j in range(min(b,4)+1)]


def polynomial(f):
    cur = {():1}
    for pair in f.values():
        nxt = Counter()
        options = terms(*pair)
        for z,count in cur.items():
            r,s = capacity(z)
            for i,j,k in options:
                if i<=4-r and j<=4-s:
                    nxt[extend(z,(i,j))] += count*k
        cur = nxt
    return cur


def size(freq):
    return sum(v[0] for v in freq.values()),sum(v[1] for v in freq.values())


def check_capacity(cur,n,m):
    total = Counter()
    for z,k in cur.items():
        total[capacity(z)] += k
    for i,j in product(range(5),repeat=2):
        assert total[i,j]==comb(n,i)*comb(m,j)
    return total[4,4]


def marked(f,gold,blind):
    n,m = size(f)
    work = f.copy()
    a,b = work.pop(gold,ABSENT)
    sub = polynomial(work)
    check_capacity(sub,n-a,m-b)
    joint,restored = Counter(),Counter()
    for z,weight in sub.items():
        r,s = capacity(z)
        for i,j,v in terms(a,b):
            if r+i>4 or s+j>4:
                continue
            key = extend(z,(i,j))
            restored[key] += weight*v
            if (r+i,s+j)==(4,4):
                joint[key,(i,j)] += weight*v
    assert restored==blind
    hyper = Counter()
    for (_,t),mass in joint.items():
        hyper[t] += mass
    for i,j in product(range(5),repeat=2):
        assert hyper[i,j]==comb(a,i)*comb(n-a,4-i)*comb(b,j)*comb(m-b,4-j)
    coverage = comb(n,4)*comb(m,4)-comb(n-a,4)*comb(m-b,4)
    assert sum(joint.values())==comb(n,4)*comb(m,4) and coverage==sum(k for (_,g),k in joint.items() if g!=ABSENT)
    return joint,coverage


def score(joint,zs,winners):
    indices = {z:i for i,z in enumerate(zs)}
    active = [(indices[z],g,mass) for (z,g),mass in joint.items() if g!=ABSENT]
    return [sum(mass*(840//len(row[i])) for i,g,mass in active if g in row[i]) for row in winners]


def select(values,params):
    def choose(linear):
        allowed = [i for i,(_,b) in enumerate(params) if not linear or b==0]
        return min(allowed,key=lambda i:(-values[i],params[i][1],abs(2*params[i][0]-1),-params[i][0]))
    return choose(True),choose(False)
