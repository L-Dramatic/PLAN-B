"""Second implementation. Direct paid-amount reconciliation and independent ordered voting."""
from fractions import Fraction
from collections import Counter
from store import check


def signal(x,y):
    return ('0' if x[0]!=y[0] else '1')+('0' if x[1]+y[1]<=15625 else '1')


def decide(table,s):
    keys = (s,s[:1],s[1:],'all')
    return tuple(table[k][cell]['action'] for k,cell in zip(('T','TA','TB','T0'),keys))


def learn(records):
    out = {}
    for name,fn,cells in [('T',lambda s:s,['00','01','10','11']),('TA',lambda s:s[:1],'01'),
                          ('TB',lambda s:s[-1],'01'),('T0',lambda s:'all',['all'])]:
        out[name] = {}
        for x in cells:
            qs = set()
            h = Counter()
            for q,s,d in records:
                if fn(s)==x:
                    qs.add(q)
                    h[d] += 1
            p = sum(k*n for k,n in h.items() if k>0)
            loss = sum(k*n for k,n in h.items() if k<0)
            out[name][x] = dict(questions=len(qs),rows=h.total(),positive=str(p),negative=str(loss),
                                net=str(p+loss),action='I' if p<=-loss else 'C')
    return out


def evaluate(v,w,g,flow,paths,nr):
    good = [(pos,i) for pos,i in enumerate(flow,1) if i in w]
    check(set(flow)<=v.keys() and (not nr or (len(flow)==len(w) and set(flow)==w.keys())),'pool support')
    costs = {}
    for lane in ('G','I'):
        obj = paths[lane]
        ids = obj['paid']
        n = len(ids)
        check(n>=2 and [i for _,i in good[:n]]==ids and (not nr or len(set(ids))==n),'paid occurrences')
        a = sum(v[i][1] for i in ids)
        b = 0 if lane=='I' else sum(w[i][1] for i in ids)
        check(a+b==obj['cost']<=250000,'spend')
        if n==len(good):
            check(nr and obj['stop'] is None,'exhaustion')
        else:
            pos,k = good[n]
            price = v[k][1]+(w[k][1] if lane=='G' else 0)
            check(obj['stop']==[pos,k,price] and a+b+price>250000,'first unpaid')
        costs[lane] = dict(n=n,unique=len(set(ids)),parent=a,child=b,cost=a+b,remain=250000-a-b,
                           stop='exhausted' if n==len(good) else 'budget',
                           exact_exhausted=int(n==len(good) and a+b==250000))
    parents = paths['I']['paid']
    groups = paths['G']['paid']
    check(groups==parents[:len(groups)],'prefix')
    state = signal(v[groups[0]],v[groups[1]])
    tables = {k:{} for k in 'ILC'}
    for i in parents:
        x = v[i][0]
        tables['I'][x] = tables['I'].get(x,0)+1
    for i in groups:
        x,y = v[i][0],w[i][0]
        for label in (x,y):
            for k in 'LC':
                tab = tables[k]
                tab[label] = tab.get(label,0)+(4 if k=='C' and x==y else 1)
    tops,scores = {},{}
    for k,tab in tables.items():
        ranking = sorted(tab,key=tab.get,reverse=True)
        t = [a for a in ranking if tab[a]==tab[ranking[0]]]
        tops[k] = t
        scores[k] = (len(t),int(g in t),Fraction(1,len(t)) if g in t else Fraction(),int(g==ranking[0]))
    return state,tables,tops,scores,costs
