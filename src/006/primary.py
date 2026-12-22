"""Primary computation. Scores never affect voting or selection."""
from collections import Counter
from fractions import Fraction as F
from random import Random
from store import check


def ordering(stream,w,seed):
    seen = list(dict.fromkeys(i for i in stream if i in w))
    tail = sorted(set(w).difference(seen))
    Random(seed).shuffle(tail)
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


def limits(r):
    rt,ri,li,lt,rw,lw,pg = [r[k] for k in 'R_top R_in L_in L_top R_wtie L_wtie P_cg'.split()]
    hit = r['overlap']==1
    if not ri:
        return F(0),F(0)
    if rt==1 or (li and lt==1):
        return F(1),F(1)
    if li:
        if not pg:
            return F(1,rt),F(1,rt)
        if not hit:
            return F(1),F(1)
        return F(1,1+min(rw,lw)),F(1,2)
    if hit:
        return F(),F()
    return F(),F(1,rt) if pg==0 else F(1)


def describe(table,g):
    wrong = {x:v for x,v in table.items() if x!=g}
    high = max(wrong.values(),default='NA')
    return dict(nvotes=sum(table.values()),distinct=len(table),cg=table.get(g,0),
                O=int(g in table),wrong=high,wtie=list(wrong.values()).count(high))


def decide(s):
    p,r,l = (s[k] for k in 'PRL')
    check(all(l[y]==p.get(y,0)+r.get(y,0) for y in set(p)|set(r)),'additivity')
    top = {}
    for m,tab in s.items():
        best = max(tab.values(),default=0)
        top[m] = [x for x in tab if tab[x]==best]
    a = top['R']
    peak = max((p.get(x,0) for x in a),default=0)
    top['X'] = [x for x in a if p.get(x,0)==peak]
    top['J'] = a if len(a)==1 else top['L']
    joint = set(a)&set(top['L'])
    check(not joint or joint==set(top['X']),'intersection')
    check(set(top['X'])<=set(a) and (len(a)!=1 or top['X']==a==top['J']),'restricted')
    return top


def tally(initial,p,r):
    combined = Counter()
    cubic = Counter()
    for x,y in zip(p,r,strict=True):
        combined.update([x,y])
        if x==y:
            cubic[x] += 8
        else:
            cubic.update([x,y])
    return dict(I=dict(Counter(initial)),P=dict(Counter(p)),R=dict(Counter(r)),L=dict(combined),C=dict(cubic))


def score(s,top,g):
    row = {}
    for m in 'IPRL':
        row.update({m+'_'+k:v for k,v in describe(s[m],g).items()})
    for m,t in top.items():
        row[m+'_top'] = len(t)
        row[m+'_in'] = int(g in t)
        row[m+'_F'] = int(t[:1]==[g])
        row[m+'_U'] = str(F(int(g in t),len(t) or 1))
    a,b = [{x for x,y in s[m].items() if x!=g and y==row[m+'_wrong']} for m in 'RL']
    row['overlap'] = int(bool(a&b)) if a and b else 'NA'
    low,high = limits(row)
    check(low<=F(row['X_U'])<=high,'X bound',row,s)
    r,l,x = [top[k] for k in 'RLX']
    h = len(set(r)&set(l))
    rt = max(s['R'].values(),default=0)
    peak = max((s['P'].get(y,0) for y in r),default=0)
    layer = 0 if not r else 1 if len(r)==1 else 2 if rt==1 else 3
    case = (0 if not r else (1 if r==l else 2 if h else 3) if len(r)==1
            else 4 if not h else 5 if h<len(l) else 6)
    row.update(X_lo=str(low),X_hi=str(high),intersection=h,R_max=rt,P_peak=peak,
        peak_n=sum(s['P'].get(y,0)==peak for y in r),layer=layer,case=case,
        shrink=int(len(x)<len(r)),rescue=int(len(r)>1 and g in x and g not in l),
        loss=int(len(r)>1 and g in l and g not in x),L_tie=int(len(l)>1))
    for u,v in ('PR','PL','RL','IL','IR','IP','XR','XL','XJ','JR','JL','XI')+(
            ('XC','LC','RC') if 'C' in s else ()):
        row[u+v+'_flip'] = int(top[u][:1]!=top[v][:1])
        row[u+v+'_set'] = int(set(top[u])!=set(top[v]))
    return row


def evaluate(flow,v,w,g,budget=250000):
    paths = charge(flow,v,w,budget)
    i,j = [paths[x]['paid'] for x in 'IG']
    check(i[:len(j)]==j,'I prefix')
    scores = tally([v[k][0] for k in i],[v[k][0] for k in j],[w[k][0] for k in j])
    tops = decide(scores)
    row = score(scores,tops,g)
    row.update(agree=sum(v[k][0]==w[k][0] for k in j),dg=sum(v[k][0]==g==w[k][0] for k in j))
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


def run_one(v,w,g,seed,pool):
    rng = Random(seed)
    flow = []
    keys = sorted(v)
    parent = 0
    for _ in range(100000):
        i = keys[rng.randrange(len(keys))]
        flow.append(i)
        if i in w:
            parent += v[i][1]
            if parent>250000:  # G cannot close later than I
                break
    else:
        check(False,'flow cap',seed)
    wr = evaluate(flow,v,w,g)
    check(all(y['stop'] for y in wr['paths'].values()),'WR termination')
    order = ordering(flow,w,seed+10000000)
    check(sorted(order)==sorted(w),'permutation')
    nr = evaluate(order,v,w,g)
    for lane,key in [('I','A'),('G','H')]:
        prefix = list(dict.fromkeys(wr['paths'][lane]['paid']))
        check(nr['paths'][lane]['paid'][:len(prefix)]==prefix,'NR prefix',seed)
        check((nr['paths'][lane]['stop'] is None)==(pool[key]<=250000),'exhaustion',seed)
    return dict(stream=flow,order=order,WR=wr,NR=nr)
