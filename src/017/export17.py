"""Assemble and independently rebuild the public sufficient statistics."""
import io,csv
from fractions import Fraction as F
from collections import Counter
import transfer,domain,explain
from integral import D,Q


def csv_bytes(rows):
    s = io.StringIO(newline='')
    w = csv.DictWriter(s,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return s.getvalue().encode()


def scored(data,proof,features,blind):
    rows,work = [],[]
    for c in 'HA':
        for q,(v,w) in sorted(data[c].items()):
            pair = features[c][q]
            cost = [F(sum(d for a,d in side),32) for side in pair]
            safe = sum(proof[q,True][0].values())
            work.append(dict(target=c,qid=q,work4=cost[0],work1=cost[1],D=D,hit=proof[q,False][1],
                             safe=safe,safe_hit=proof[q,True][1]))
            for i,(a,b) in enumerate(zip(v,w,strict=True)):
                rows.append(dict(target=c,qid=q,sid=i,correct840=a,safe840=b,denominator=Q))
    return dict(questions=work,scores=rows,marked=explain.aggregate(data,proof))


def create(data,locked,independent,raw):
    assert transfer.choices(data)==locked
    core = transfer.decision_tables(data,locked,independent)
    pairs = core['transfer']
    core.update(transfer.contributions(data,pairs))
    core.update(explain.by_pattern(pairs,raw['marked'],explain.totals(data)))
    core['budget'] = explain.cost_table(raw['questions'],pairs)
    for c in 'HA':
        group = [r for r in raw['questions'] if r['target']==c]
        assert sum(v['hit'] for v in group)==sum(v['mass'] for v in core['gold'] if v['target']==c and v['group']!='none')
        assert sum(v['safe'] for v in group)==sum(v['safe'] for v in raw['marked'] if v['target']==c)
        assert sum(v['safe_hit'] for v in group)==sum(v['safe'] for v in raw['marked'] if v['target']==c and (v['g4'] or v['g1']))
    return core


def read_csv(root,name):
    with (root/(name+'.csv')).open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def verify(root):
    zs,grid,params,winners = domain.universe()
    raw = {}
    for name in ('questions','scores','marked'):
        raw[name] = [{k:v if k in ('qid','target','work4','work1') else int(v) for k,v in r.items()}
                     for r in read_csv(root,name)]
    data = {'H':{},'A':{}}
    by = {}
    for r in raw['questions']:
        c,q = r['target'],r['qid']
        assert q not in by and r['D']==D and 0<=r['safe_hit']<=r['safe']<=D
        assert r['safe_hit']<=r['hit']<=D
        by[q] = r
        data[c][q] = ([],[])
    assert all(len(v)==30 for v in data.values())
    for r in raw['scores']:
        q = r['qid']
        v,w = data[r['target']][q]
        assert r['sid']==len(v) and r['denominator']==Q
        a,b = r['correct840'],r['safe840']
        assert 0<=b<=a<=840*by[q]['hit'] and b<=840*by[q]['safe_hit']
        v.append(a)
        w.append(b)
    assert all(len(x)==len(params) for g in data.values() for x,y in g.values())
    locked = transfer.choices(data)
    outputs = {**domain.tables(),**create(data,locked,data,raw)}
    for k,v in outputs.items():
        assert (root/(k+'.csv')).read_bytes()==csv_bytes(v),k
    print('Public exact match',len(outputs),'tables',len(raw['scores']),'scores',outputs['decision'][0]['verdict'])
    return len(outputs)
