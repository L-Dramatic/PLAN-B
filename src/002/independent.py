"""独立整数复算。只共享存储和锁校验，不导入 replay。"""
import csv
import json
import math
import random
from collections import Counter
from zipfile import ZipFile
from storage import ZIP, P, ROOT, digest, read, save, lock, validate, frozen

checked, failed, context = Counter(), Counter(), {}


def test(name, left, right, approximate=False):
    checked[name] += 1
    if approximate and left is not None and right is not None:
        ok = abs(left-right)<=1e-10
    else:
        ok = left==right
    if not ok:
        if not failed:
            save(P/'first_failure.json',[context.copy(),name,left,right])
        failed[name] += 1


def records(raw):
    rows = [json.loads(x) for x in raw.splitlines()]
    result = {x['problem_num']:x for x in rows}
    test('unique',len(result),len(rows))
    return result


def allowed(x, integer):
    return bool(x and len(x)>=2 and x[0] not in (None,'PARSE_FAILED')
                and isinstance(x[1],(int,float)) and (int(x[1]) if integer else x[1])>0)


def reconstruct(row):
    parents, children = row['all_answers'],row['regen_answers']
    groups, cells = {},Counter()
    correct = str(row['gold_answer'])
    for i,(p,seq) in enumerate(zip(parents,children)):
        if not seq:
            continue
        r = seq[0]
        if allowed(p,True) and allowed(r,True):
            groups[i] = [str(p[0]),str(r[0]),int(p[1]),int(r[1])]
        if allowed(p,False) and allowed(r,False):
            x,y = str(p[0]),str(r[0])
            key = {(True,True):'CC',(True,False):'CW',(False,True):'WC',
                   (False,False):'WS' if x==y else 'WO'}[x==correct,y==correct]
            cells[key] += 1
    return groups,cells


def recount(paid, pool):
    flat = [a for i in paid for a in pool[i][:2]]
    freq = Counter(flat)
    double = Counter(pool[i][0] for i in paid if pool[i][0]==pool[i][1])
    keys = list(dict.fromkeys(flat))
    cubic = {k:freq[k]+6*double[k] for k in keys}
    return keys,dict(freq),cubic


def outcome(a,b,truth):
    if a==b:
        if a is None:
            return 'none'
        return 'both_ok' if a==truth else 'wrong_same'
    if a==truth:
        return 'H'
    return 'G' if b==truth else 'wrong_diff'


def main():
    cfg = frozen()
    validate('main')
    audit = read(P/'audit.json')
    with ZipFile(ZIP) as f:
        a = f.read(ROOT+'_init.jsonl')
        b = f.read(ROOT+'_rm25pct_full_x3.jsonl')
    test('plain hash',digest(a),cfg['plain_sha256'])
    test('x3 hash',digest(b),audit['x3_sha256'])
    init,other = records(a),records(b)
    mapping = read(P/'mapping.json')
    anon = {key:q for q,key in mapping}
    test('order',list(init),list(anon))
    test('coverage',sorted(init),sorted(other))
    slots = read(P/'slots.json')
    with (P/'diagnostics.csv').open() as f:
        diag = {d['qid']:d for d in csv.DictReader(f)}
    with (P/'repeat.csv').open() as f:
        public = {(d['qid'],int(d['trial'])):d for d in csv.DictReader(f)}
    test('size',[len(diag),len(public)],[30,15000])
    pools, rates, sums = {},[],Counter()
    for q in init:
        key = anon[q]
        context.update(qid=key)
        original = init[q]['all_answers']
        rec = other[q]
        test('gold', [init[q]['gold_answer'], type(init[q]['gold_answer']) is str],
             [rec['gold_answer'],type(rec['gold_answer']) is str])
        d = diag[key]
        pool,t = reconstruct(rec)
        pools[q] = pool
        test('pool',pool,{int(i):v for i,v in slots[key]['pool'].items()})
        test('pool size',len(pool),int(d['pool']))
        for name in ['CC','CW','WC','WS','WO']:
            test(name,t[name],int(d[name]))
        pos = t['CC']+t['CW']
        neg = t['WS']+t['WO']+t['WC']
        test('denominators',[pos,neg],[int(d['C']),int(d['W'])])
        if pos and neg:
            # 成功重现的初答得满分，其余得半分，满分对半分为胜。
            wins = t['CC']*(neg-t['WS'])
            ties = t['CC']*t['WS']+t['CW']*(neg-t['WS'])
            auc = (2*wins+ties)/(2*pos*neg)
            test('question AUC',auc,float(d['auc']),True)
            rates.append((t['CC']/pos,t['WS']/neg,auc))
        x = rec['regen_answers']
        batches = dict(init=original,ALL=[v for seq in x for v in seq],
                       FIRST=[seq[0] for seq in x if seq],VALID=[x[i][0] for i in pool])
        for label,batch in batches.items():
            ns = [u[1] for u in batch if u and len(u)>1 and u[1] is not None]
            for k,v in [('_sum',sum(ns)),('_n',len(ns))]:
                test(label+k,v,float(d[label+k]))
                sums[label+k] += v
    metrics = dict(Qstar=len(rates),N=max(len(x['all_answers']) for x in init.values()))
    for i,k in enumerate(['rC','rW','auc']):
        metrics[k] = math.fsum(r[i] for r in rates)/len(rates) if rates else None
    metrics['D'] = metrics['rC']-metrics['rW'] if rates else None
    if rates:
        test('AUC identity',metrics['auc'],(1+metrics['D'])/2,True)
    for k in ['init','ALL','FIRST','VALID']:
        metrics[k] = sums[k+'_sum']/sums[k+'_n'] if sums[k+'_n'] else None
    hits = {m:Counter() for m in 'LC'}
    rng = random.Random(45)
    with (P/'trace.jsonl').open(encoding='utf8') as log,(P/'states.jsonl').open() as states:
        for trial in range(1,501):
            test('RNG prior',json.dumps(rng.getstate()),next(states).strip())
            for q,pool in pools.items():
                key = anon[q]
                context.update(trial=trial,qid=key)
                tr = json.loads(next(log))
                row = tr['row']
                test('trace vs repeat',{k:str(v) for k,v in row.items()},public[key,trial])
                keys = list(pool)
                n = max(1,10000000//min(sum(v[2:]) for v in pool.values())) if keys else 0
                test('draw count',tr['n'],n)
                left, paid, overflow = 250000,[],None
                for j in range(n):
                    idx = keys[math.floor(len(keys)*rng.random())]
                    fee = sum(pool[idx][2:])
                    if fee>left:
                        overflow = [idx,fee]
                        for _ in range(n-j-1):
                            rng.random()
                        break
                    paid.append(idx)
                    left -= fee
                test('paid order',paid,tr['paid'])
                test('overflow',overflow,tr['overflow'])
                first,lin,cub = recount(paid,pool)
                test('insertion',first,tr['first_seen'])
                test('order and diversity',[len(paid),len(set(paid)),len(first),
                     sum(pool[j][0]==pool[j][1] for j in paid)],
                     [row[k] for k in ['groups','unique_slots','distinct','agree']])
                for field,value in [('parent_cost',sum(pool[i][2] for i in paid)),
                                    ('regen_cost',sum(pool[i][3] for i in paid)),
                                    ('cost',250000-left),('groups',len(paid))]:
                    test(field,value,row[field])
                    sums[field] += value
                winners = []
                for m,scale,table in [('L',2,lin),('C',8,cub)]:
                    ranked = sorted(first,key=lambda k:-table[k])
                    win = ranked[0] if ranked else None
                    winners.append(win)
                    top = sum(table[k]==table[win] for k in first)
                    gap = table[win]-table[ranked[1]] if len(first)>1 else 'NA'
                    test(m+' scores',list(table.items()),[(k,v*scale) for k,v in tr['tables'][m].items()])
                    test(m+' winner',win,tr['winners'][m])
                    test(m+' tie and gap',[top,int(top>1),scale,gap],
                         [row[m+'_'+k] for k in ('top','tie','scale','gap')])
                truth = init[q]['gold_answer']
                for m,w in zip('LC',winners):
                    h = int(w is not None and w==truth)
                    hits[m][key] += h
                    test(m+' correct',h,row[m+'_ok'])
                a,b = winners
                test('case',outcome(a,b,truth),row['case'])
                test('switch flags',[int(a!=b),int(a==b and a is not None),int(a is None and b is None),
                     int(a!=b and row['L_top']==row['C_top']==1)],
                     [row[k] for k in ['switch','same_win','no_answer','strict_switch']])
                if len(first)<=2:
                    test('binary invariant',a,b)
        test('RNG final',json.dumps(rng.getstate()),next(states).strip())
        test('end of log',log.read()+states.read(),'')
    for m in 'LC':
        for k,v in hits[m].items():
            test(m+' hits',v,int(diag[k][m+'_ok']))
        metrics[m+'_acc'] = sum(hits[m].values())/15000
        metrics[m+'_ci'] = 2*math.sqrt(sum(v*(500-v) for v in hits[m].values())/(500**3*900))
    for field in ('parent_cost','regen_cost','cost','groups'):
        metrics[field] = sums[field]/15000
    original = read(P/'metrics.json')
    test('metric set',sorted(original),sorted(metrics))
    for k in metrics:
        test('unrounded',metrics[k],original[k],True)
    result = dict(metrics=metrics,checked=dict(checked),differences={k:failed[k] for k in checked})
    save(P/'independent.json',result)
    lock('independent',['independent.json'],cfg['commands']['independent'])
    print('comparisons',sum(checked.values()),'differences',dict(failed))
    if failed:
        raise ValueError('independent discrepancy')


if __name__=='__main__':
    main()
