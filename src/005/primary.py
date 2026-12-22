"""Primary simulation. WR is archived, never regenerated."""
from collections import Counter
from fractions import Fraction as F
from random import Random
from store import check


def ordering(stream,w,seed):
    seen = list(dict.fromkeys(i for i in stream if i in w))
    tail = sorted(set(w).difference(seen))
    rng = Random(seed)
    for k in range(len(tail)-1,0,-1):
        z = rng.randrange(k+1)
        tail[k],tail[z] = tail[z],tail[k]
    return seen+tail


def charge(flow,v,w,budget):
    paths = {}
    for lane in 'IG':
        paid = []
        cost = 0
        stop = None
        for pos,i in enumerate(flow,1):
            if i not in w:
                continue
            fee = v[i][1]+(w[i][1] if lane=='G' else 0)
            if cost+fee>budget:
                stop = [pos,i,fee]
                break
            cost += fee
            paid.append(i)
        paths[lane] = dict(paid=paid,cost=cost,stop=stop)
    return paths


def limits(n,P,L):
    g = L['cg']-P['cg']
    if not g:
        return F(0),F(0)
    s = n-g
    d,p = L['distinct']-L['O'],P['distinct']-P['O']
    a,b = [x['wrong'] if x['wtie'] else 0 for x in (L,P)]
    u = min(a,s-max(0,d-p-1))
    lo = F(1) if g>u else F(1,1+min(d,s//g)) if g==u else F()
    k = max(0,s-d*(g-1),L['wtie'] if a-b==g else 0)
    hi = F() if a-b>g or s>d*g else F(1,1+k)
    return lo,hi


def describe(table,g):
    wrong = {x:v for x,v in table.items() if x!=g}
    high = max(wrong.values(),default='NA')
    return dict(nvotes=sum(table.values()),distinct=len(table),cg=table.get(g,0),
                O=int(g in table),wrong=high,wtie=list(wrong.values()).count(high))


def vote(initial,p,r,g):
    l = Counter(x for group in zip(p,r) for x in group)
    tables = dict(I=Counter(initial),P=Counter(p),R=Counter(r),L=l)
    check(all(l[x]==tables['P'][x]+tables['R'][x] for x in l),'additivity')
    top = {}
    for m,s in tables.items():
        best = max(s.values(),default=0)
        top[m] = [x for x in s if s[x]==best]
    desc = {m:describe(s,g) for m,s in tables.items()}
    lo,hi = limits(len(p),desc['P'],desc['L'])
    row = dict(lo=str(lo),hi=str(hi),L_tie=int(len(top['L'])>1),
               agree=sum(x==y for x,y in zip(p,r)),dg=sum(x==y==g for x,y in zip(p,r)))
    for m,d in desc.items():
        t = top[m]
        d.update(top=len(t),**{'in':int(g in t)},F=int(t[:1]==[g]),U=str(F(int(g in t),len(t) or 1)))
        row.update({m+'_'+k:v for k,v in d.items()})
    def errors(m):
        return {x for x,v in tables[m].items() if x!=g and v==desc[m]['wrong']}
    a,b = errors('R'),errors('L')
    row['overlap'] = int(bool(a&b)) if a and b else 'NA'
    for x,y in ('PR','PL','RL','IL','IR','IP'):
        row[x+y+'_flip'] = int(top[x][:1]!=top[y][:1])
        row[x+y+'_set'] = int(set(top[x])!=set(top[y]))
    check(lo<=F(row['R_U'])<=hi,'bounds',row)
    check(row['P_U']!='1' or row['R_U']!='1' or row['L_U']=='1','two strict winners',row)
    return {m:dict(s) for m,s in tables.items()},top,row


def evaluate(flow,v,w,g,budget=250000):
    paths = charge(flow,v,w,budget)
    i,j = [paths[x]['paid'] for x in 'IG']
    check(i[:len(j)]==j,'I prefix')
    scores,tops,row = vote([v[k][0] for k in i],[v[k][0] for k in j],[w[k][0] for k in j],g)
    for name,path in paths.items():
        paid = path['paid']
        pos = path['stop']
        cost = path['cost']
        a = sum(v[k][1] for k in paid)
        check(cost<=budget and (not pos or pos[2]+cost>budget),'cutoff')
        info = dict(n=len(paid),unique=len(set(paid)),parent=a,child=cost-a,cost=cost,
                    remain=budget-cost,empty=int(not paid),stop='budget' if pos else 'exhausted',
                    exact_exhausted=int(pos is None and budget==cost))
        row.update({name+'_'+k:v for k,v in info.items()})
    return dict(paths=paths,scores=scores,tops=tops,row=row)


def run_one(trial,v,w,g,seed,anchor,pool):
    flow = trial['stream']
    check(trial['seed']==seed and all(type(i)==int and i in v for i in flow),'seed stream',seed)
    wr = evaluate(flow,v,w,g)
    for x,path in wr['paths'].items():
        check(path==trial['paths'][x] and path['stop'] is not None,'WR path',seed,x)
    for m in 'IPL':
        check(list(wr['scores'][m].items())==list(trial['scores'][m].items())
              and wr['tops'][m]==trial['tops'][m],'WR tables',seed,m)
    for k,val in anchor.items():
        check(str(wr['row'][k])==val==str(trial['row'][k]),'WR public',seed,k)
    order = ordering(flow,w,seed+10000000)
    check(sorted(order)==sorted(w),'permutation')
    nr = evaluate(order,v,w,g)
    for lane,key in [('I','A'),('G','H')]:
        prefix = list(dict.fromkeys(wr['paths'][lane]['paid']))
        check(nr['paths'][lane]['paid'][:len(prefix)]==prefix,'NR prefix',seed)
        check((nr['paths'][lane]['stop'] is None)==(pool[key]<=250000),'exhaustion',seed)
    return dict(stream=flow,order=order,WR=wr,NR=nr)
