"""离线重建。只读公开统计、协议与输入参照。无第三方依赖。"""
from collections import Counter, defaultdict
import csv
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path

R = Path('reports/002')
D = Path('reports/001')
CASES = ['both_ok','G','H','wrong_same','wrong_diff','none']


def rows(path):
    with path.open(encoding='utf8') as f:
        yield from csv.DictReader(f)


def ensure(x,msg):
    if not x:
        raise ValueError(msg)


def avg(xs):
    return math.fsum(xs)/len(xs) if xs else None


def estimate(h):
    p = [n/500 for n in h]
    return avg(p),2*math.sqrt(math.fsum(x*(1-x) for x in p)/(500*len(p)**2))


def prior():
    old = {r['qid']:r for r in rows(D/'diagnostics.csv')}
    obs = defaultdict(dict)
    for r in rows(D/'repeat.csv'):
        q,t = r['qid'],int(r['trial'])
        ensure(q in old and 1<=t<=500 and t not in obs[q],'001 trial')
        obs[q][t] = int(r['mv_ok'])
    hits = {q:sum(seq.values()) for q,seq in obs.items()}
    ensure(len(hits)==len(old)==30 and all(len(obs[q])==500 and h==int(old[q]['mv_ok'])
           for q,h in hits.items()),'001 totals')
    return hits,old


def analyze():
    cfg = json.loads((R/'protocol.json').read_bytes())
    inp = json.loads((R/'inputs.json').read_bytes())
    for name,h in cfg['prior'].items():
        ensure(hashlib.sha256((D/name).read_bytes()).hexdigest()==h,'001 hash')
    mv,old = prior()
    diag = list(rows(R/'diagnostics.csv'))
    keys = {r['qid'] for r in diag}
    ensure(len(keys)==len(diag)==30,'002 coverage')
    cross = inp['local']['cross'] and set(mv)==keys and all(int(d['cross']) for d in diag)
    estimates = {}
    rates, cells = [], Counter()
    seen, totals, strata = defaultdict(set),defaultdict(Counter),defaultdict(Counter)
    sums = Counter()
    for row in rows(R/'repeat.csv'):
        q,t,kind = row['qid'],int(row['trial']),row['case']
        ensure(q in keys and 1<=t<=500 and t not in seen[q],'002 trial')
        seen[q].add(t)
        a = {k:int(v) for k,v in row.items() if k not in ('case','qid') and v!='NA'}
        n = a['groups']
        diversity = a['distinct']
        ensure(a['cost']==a['parent_cost']+a['regen_cost']<=250000 and
               0<=a['unique_slots']<=n and 0<=a['agree']<=n and 0<=diversity<=2*n and
               (n==0)==(diversity==0)==bool(a['no_answer']),'cost and shape')
        for m,scale in [('L',2),('C',8)]:
            top = a[m+'_top']
            ensure(a[m+'_scale']==scale and 0<=top<=diversity and (top==0)==(n==0)
                   and (top>1)==bool(a[m+'_tie']),'tie')
            ensure((row[m+'_gap']=='NA')==(diversity<2),'missing margin')
            if diversity>=2:
                ensure(a[m+'_gap']>=0 and (a[m+'_gap']==0)==(top>1),'gap')
        expected = {'both_ok':(1,1,1,0),'G':(0,1,0,0),'H':(1,0,0,0),
                    'wrong_same':(0,0,1,0),'wrong_diff':(0,0,0,0),'none':(0,0,0,1)}
        ensure(tuple(a[k] for k in ('L_ok','C_ok','same_win','no_answer'))==expected[kind],'case')
        mask = str(a['L_tie'])+str(a['C_tie'])
        ensure(a['switch']==int(kind in ('G','H','wrong_diff')) and
               a['strict_switch']==int(a['switch'] and mask=='00'),'change')
        group = str(min(diversity,3))+':'+mask
        for bucket in [strata[group],totals[q],sums]:
            bucket['trials'] += 1
            bucket[kind] += 1
            for k in ('L_ok','C_ok','L_tie','C_tie','groups','unique_slots','agree',
                      'parent_cost','regen_cost','cost','switch','strict_switch'):
                bucket[k] += a[k]
            if a['strict_switch']:
                for k in ('groups','agree','L_gap','C_gap'):
                    bucket['strict_'+k] += a[k]
    diff = {}
    for d in diag:
        q = d['qid']
        z = totals[q]
        v = {k:int(d[k]) for k in ['CC','CW','WC','WS','WO','C','W','pool','parents',
             'drop_parent','drop_first','paired','qstar','init_slots','regen_slots']}
        ensure(len(seen[q])==500 and z['trials']==sum(z[k] for k in CASES)==500,'trials')
        for k in set(CASES+list(z))-{'trials','strict_groups','strict_agree','strict_L_gap','strict_C_gap'}:
            ensure(z[k]==int(d[k]),'diagnostic '+k)
        ensure(z['G']-z['H']==z['C_ok']-z['L_ok']==int(d['net']),'flip conservation')
        ensure(v['C']==v['CC']+v['CW'] and v['W']==v['WC']+v['WS']+v['WO']
               and v['paired']==v['C']+v['W'] and v['qstar']==int(min(v['C'],v['W'])>0),'counts')
        ensure(v['pool']+v['drop_parent']+v['drop_first']==v['parents'] and
               sum(int(d['arity'+str(j)]) for j in range(4))==v['parents'] and
               int(d['VALID_n'])==v['pool'],'pool')
        ensure(float(d['known_total'])==sum(float(d[k]) for k in
              ['valid_parent_sum','VALID_sum','excluded_known','conversion_delta']),'excluded costs')
        for field in ('CC','CW','WC','WS','WO','C','W','paired','parents','pool','drop_parent','drop_first'):
            cells[field] += v[field]
        if v['qstar']:
            rates.append((v['CC']/v['C'],v['WS']/v['W']))
        if cross:
            ensure(int(d['init_sum'])==int(old[q]['init_sum']) and int(d['init_n'])==int(old[q]['init_n']),
                   '001 lengths')
            diff[q] = {m:z[m+'_ok']-mv[q] for m in 'LC'}
            ensure(all(diff[q][m]==int(d[m+'_minus_MV']) for m in 'LC'),'cross-round differences')
    estimates['Qstar'] = len(rates)
    for i,k in enumerate(['rC','rW']):
        estimates[k] = avg([r[i] for r in rates])
    estimates['D'] = estimates['rC']-estimates['rW'] if rates else None
    estimates['auc'] = (1+estimates['D'])/2 if rates else None
    estimates['N'] = max(int(d['init_slots']) for d in diag)
    lengths = {}
    for k in ('init','ALL','FIRST','VALID'):
        num = sum(float(d[k+'_sum']) for d in diag)
        den = sum(int(d[k+'_n']) for d in diag)
        lengths[k] = [num,den]
        estimates[k] = num/den if den else None
    h = {m:[totals[q][m+'_ok'] for q in sorted(keys)] for m in 'LC'}
    for m in 'LC':
        estimates[m+'_acc'],estimates[m+'_ci'] = estimate(h[m])
    estimates['mv_acc'],estimates['mv_ci'] = estimate(list(mv.values()))
    for k in ['cost','parent_cost','regen_cost','groups']:
        estimates[k] = avg([z[k]/500 for z in totals.values()])
    ranks = sorted(mv,key=lambda q:(mv[q],q))[:5]
    if cross:
        ensure([q[:6] for q in ranks]==cfg['top5_prefixes'],'top five mismatch')
    cohorts = {}
    if cross:
        for name,subset in [('top5',set(ranks)),('rest',keys-set(ranks)),('full',keys)]:
            cohorts[name] = dict(mv_errors=sum(500-mv[q] for q in subset),
                                 **{m:sum(diff[q][m] for q in subset) for m in 'LC'})
    bins = []
    for i in range(4):
        for mask in ('00','10','01','11'):
            b = strata[str(i)+':'+mask]
            bins.append(dict(diversity='3+' if i==3 else str(i),tie_LC=mask,
                             **{k:b[k] for k in ['trials','switch',*CASES,'agree','groups',
                                 'strict_agree','strict_groups','strict_L_gap','strict_C_gap']}))
    binary_errors = sum(b['switch'] for b in bins if b['diversity']!='3+')
    return decide(cfg,inp,estimates,lengths,diag,h,mv,cells,sums,bins,binary_errors,cohorts)


def display(k,x):
    if x is None:
        return None
    if k in ('rC','rW','D'):
        return f'{100*x:.1f}'
    if k in ('N','init','ALL','FIRST','VALID'):
        return str(int(round(x)))
    return f'{x:.3f}'


def decide(cfg,inp,x,lengths,diag,h,mv,cells,sums,bins,binary_errors,cohorts):
    local,ref = inp['local'],inp['reference']
    paper = {k:display(k,x[k])==v for k,v in cfg['paper'].items()}
    main = all(paper[k] for k in ('rC','rW','D','mv_acc','L_acc','C_acc'))
    extra = all(paper[k] for k in ('auc','mv_ci','L_ci','C_ci'))
    compare = {'meta':ref['meta']==cfg['meta']}
    for m in 'LC':
        for field,k in [('acc',m+'_acc'),('ci',m+'_ci'),('mean_tokens','cost'),('n_samples','groups')]:
            val = round(x[k],cfg['precision'][field])
            compare[m+'_'+field] = val==cfg['reference'][m][field]==ref[m][field]
    high = all(compare.values())
    complete = (not binary_errors and local['unique_gold_keys'] and local['tests'] and
                local['independent'] and local['order_and_winners'] and
                all(int(d['pool'])>0 for d in diag) and sums['trials']==15000 and bool(x['Qstar']))
    mismatch = sum(sum(int(d[k]) for k in ('answer_mismatch','token_mismatch','length_gap',
                   'meta_mismatch','missing_slots')) for d in diag)
    core = ('未完成' if not complete else '未复现' if not main else '论文显示吻合，仍待核验'
            if mismatch or not extra or not high else '核心复现通过')
    length_pass = (all(paper[k] for k in ('N','init','ALL')) and
                   lengths['init']==[42851308,3840] and local['lengths_verified'])
    conditional = None
    if high and complete and cohorts:
        v = {m:sum(n*(500-n) for n in h[m]) for m in 'LC'}
        bound = ((Decimal(str(cfg['reference']['C']['ci']))-Decimal('0.0000005'))**2-
                 (Decimal(str(cfg['reference']['L']['ci']))+Decimal('0.0000005'))**2)*500**3*900/4
        l1 = sum(abs(a-b) for a,b in zip(h['L'],h['C']))
        tests = {}
        for m,expected,delta,floor in [('L',13307,93,67),('C',13317,103,77)]:
            tests[m+'_correct'] = sum(h[m])==expected
            tests[m+'_delta'] = sum(h[m])-sum(mv.values())==delta
            tests[m+'_top5'] = cohorts['top5'][m]>=floor
        tests.update(rest=cohorts['rest']['mv_errors']==26, net=sum(h['C'])-sum(h['L'])==10,
                     bound=(bound==Decimal('13829.68125') and v['C']-v['L']>=bound),
                     L1=l1>=28,G=sums['G']>=19,H=sums['H']>=9)
        conditional = dict(V=v,Vdiff=v['C']-v['L'],lower=float(bound),L1=l1,tests=tests)
    return dict(core=core,table26=length_pass,three_tables=core=='核心复现通过' and length_pass,
                paper=paper,high_precision=compare,metrics=x,lengths=lengths,cells=dict(cells),
                pairing_conflicts=mismatch,binary_counterexamples=binary_errors,
                totals={k:sums[k] for k in [*CASES,'trials','L_ok','C_ok','switch','strict_switch',
                        'L_tie','C_tie','cost','groups','unique_slots','parent_cost','regen_cost',
                        'agree','strict_agree','strict_groups','strict_L_gap','strict_C_gap']},
                cohorts=cohorts,conditional=conditional,strata=bins)


if __name__=='__main__':
    print(json.dumps(analyze(),ensure_ascii=False,indent=2))
