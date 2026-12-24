from fractions import Fraction as F
from collections import Counter
from store import check

CELLS = {'T':['00','01','10','11'],'TA':['0','1'],'TB':['0','1'],'T0':['all']}


def visible(equal,first_cost,second_cost):
    return str(int(equal))+str(int(16*(first_cost+second_cost)>250000))


def pilot(v,paths):
    i,g = [paths[k]['paid'] for k in 'IG']
    check(len(g)>=2 and i[:len(g)]==g,'common two')
    (x,a),(y,b) = [v[k] for k in i[:2]]
    check([v[k] for k in g[:2]]==[v[k] for k in i[:2]],'pilot match')
    return visible(x==y,a,b)


def group(s):
    return dict(T=s,TA=s[0],TB=s[1],T0='all')


def choose(policy,s):
    return {k:policy[k][x]['action'] for k,x in group(s).items()}


def freeze(records):
    bins = {k:{x:[0,set(),F(),F()] for x in levels} for k,levels in CELLS.items()}
    for q,s,i,c in records:
        d = c-i
        for k,x in group(s).items():
            a = bins[k][x]
            a[0] += 1
            a[1].add(q)
            a[2+(d<0)] += d
    for table in bins.values():
        for x,(n,qs,p,l) in table.items():
            table[x] = dict(rows=n,questions=len(qs),positive=str(p),negative=str(l),net=str(p+l),
                            action='C' if p+l>0 else 'I')
    return bins


def replay(flow,v,w,nr):
    check(all(k in v for k in flow) and (not nr or sorted(flow)==sorted(w)),'sequence')
    paths = {}
    for lane in 'IG':
        paid,total,stop = [],0,None
        for j,k in enumerate(flow,1):
            if k not in w:
                continue
            price = v[k][1]+(w[k][1] if lane=='G' else 0)
            if total+price>250000:
                stop = [j,k,price]
                break
            paid.append(k)
            total += price
        check(nr or stop,'WR boundary')
        paths[lane] = dict(paid=paid,cost=total,stop=stop)
    return paths


def votes(v,w,paths):
    i = Counter(v[k][0] for k in paths['I']['paid'])
    pairs = [(v[k][0],w[k][0]) for k in paths['G']['paid']]
    l = Counter(a for pair in pairs for a in pair)
    c = l.copy()
    for a,b in pairs:
        if a==b:
            c[a] += 6
    return dict(I=i,C=c,L=l)


def top(table):
    peak = max(table.values())
    return [k for k,x in table.items() if x==peak]


def score(t,g):
    return dict(top=len(t),**{'in':int(g in t)},U=F(int(g in t),len(t)),F=int(t[0]==g))


def costs(v,paths):
    out = {}
    for k,path in paths.items():
        a = path['paid']
        total = path['cost']
        base = sum(v[j][1] for j in a)
        out[k] = dict(n=len(a),unique=len(set(a)),parent=base,child=total-base,cost=total,
                      remain=250000-total,stop='budget' if path['stop'] else 'exhausted',
                      exact_exhausted=int(path['stop'] is None and total==250000))
    return out


def changes(t,b,g):
    return dict(set=int(set(t)!=set(b)),flip=int(t[0]!=b[0]),
                kind=('same' if t==b else 'both_tied' if min(len(t),len(b))>1 else
                      'to_tie' if len(t)>1 else 'from_tie' if len(b)>1 else
                      'rescue' if t[0]==g else 'loss' if b[0]==g else 'wrong_switch'))
