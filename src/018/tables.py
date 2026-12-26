import csv,io
from fractions import Fraction as F
from collections import defaultdict,Counter
from domain import H
from count import D,N


def csv_bytes(rows):
    b = io.StringIO(newline='')
    w = csv.DictWriter(b,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return b.getvalue().encode()


def parse(text):
    return [{k:v if k in ('qid','target','h','action') else F(v) if k=='w' else int(v) for k,v in r.items()}
            for r in csv.DictReader(io.StringIO(text))]


def validate(rows,ws):
    index,qs,front = {},{},{}
    for r in rows:
        q,h,a,i = [r[k] for k in ('qid','h','action','sid')]
        assert qs.setdefault(q,r['target'])==r['target'] and h in H and ws[i]==r['w']
        k = q,h,a,i
        assert k not in index
        index[k] = r
        d,n,m = r['D'],r['mass'],r['safe']
        assert d==D[a] and 0<=m<=n<=d and n%(d//N)==0
        assert r['hit']+r['new']+r['miss']==n and min(r[t] for t in ('hit','new','miss','extra','first_work','plus','minus'))>=0
        assert 0<=r['safe_stop']<=r['stop']<=840*r['hit']
        assert 0<=r['safe_correct']<=r['correct']<=840*(r['hit']+r['new'])
        assert max(r['safe_stop'],r['safe_correct'])<=840*m
        assert r['correct']-r['stop']==r['delta']==r['plus']-r['minus']
        assert r['safe_correct']-r['safe_stop']==r['clean']
        assert ws[i]!=1 or (r['delta']==r['clean']==r['plus']==r['minus']==0)
        t = tuple(F(r[j],d) for j in ('mass','first_work','stop','hit'))
        assert front.setdefault((q,h),t)==t
        assert all(index[q,h,a,next(iter(ws))][j]==r[j] for j in ('extra','safe','safe_stop','new','miss'))
    assert len(index)==15000 and Counter(qs.values())=={'A':30,'H':30}
    assert all(sum(front[q,h][0] for h in H)==1 for q in qs)
    return index,qs


def select(weights,scores):
    return min(weights,key=lambda i:(-scores[i],abs(2*weights[i]-1),-weights[i]))


def fit(ix,qs,ws,scope):
    ids = [q for q,c in qs.items() if q!=scope and (scope not in ('H','A') or c==scope)]
    key = 'clean' if scope=='clean' else 'delta'
    rows = []
    base,fee = F(0),F(0)
    pair = [[],[]]
    for h in H:
        for j,a in enumerate('RS'):
            d = D[a]*len(ids)
            scores = {i:sum(ix[q,h,a,i][key] for q in ids) for i in ws}
            i = select(ws,scores)
            def total(k):
                return sum(ix[q,h,a,i][k] for q in ids)
            p,c = F(total('mass'),d),F(total('extra'),d)
            g = F(scores[i],840*d)
            assert min(c,g)>=0
            pair[j].append((c,g))
            o,u = F(total('stop'),840*d),F(total('first_work'),d)
            if j==0:
                base += o
                fee += u
            eq = next(k for k,w in ws.items() if w==F(1,2))
            row = dict(scope=scope,h=h,action=a,n=len(ids),p=p,first=u,stop=o,sid=i,w=ws[i],cost=c,
                       gain=g,equal_gain=F(scores[eq],840*d))
            for k in ('hit','new','miss','plus','minus','safe'):
                row['full_'+k] = F(total(k),d*(840 if k in ('plus','minus') else 1))
            rows.append(row)
    return pair,base,fee,rows


def refit(ix,qs,ws,scope):
    # Alternative aggregation using subtraction for deletions and sorted representatives.
    omit = scope if scope in qs else None
    bucket = [q for q in qs if scope not in ('A','H') or qs[q]==scope]
    order = sorted(ws,key=lambda i:(abs(ws[i]-F(1,2)),-ws[i]))
    for a in 'RS':
        for h in H:
            vals = {}
            for i in order:
                def diff(q):
                    r = ix[q,h,a,i]
                    prefix = 'safe_' if scope=='clean' else ''
                    return r[prefix+'correct']-r[prefix+'stop']
                vals[i] = sum(map(diff,bucket))-(diff(omit) if omit else 0)
            yield max(vals,key=vals.get)
