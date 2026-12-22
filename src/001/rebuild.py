"""公开表离线复算。标准库，无网络、无私有依赖。不从论文或对账结果填充观测。"""
from collections import Counter, defaultdict
import csv
from pathlib import Path
import math
import json

R = Path('reports/001')
NA = 'NA'


def require(test, msg):
    if not test:
        raise ValueError(msg)


def load(name):
    with (R/name).open(encoding='utf8') as f:
        return list(csv.DictReader(f))


def recompute():
    diag = load('diagnostics.csv')
    trials = load('repeat.csv')
    require(len(diag)==len(set(d['qid'] for d in diag))==30,'Q')
    require(len(trials)==15000,'repeats')
    grouped = defaultdict(dict)
    for r in trials:
        q, i = r['qid'],int(r['trial'])
        require(i not in grouped[q] and 1<=i<=500,'trial key')
        require(all(r[k]==NA for k in ('linear_ok','linear_tie','cubic_ok','cubic_tie',
                                       'pc_cost','pc_n','same_win','both_none')),'unexpected PC')
        require(0<=int(r['mv_cost'])<=250000 and int(r['mv_n'])>=0,'budget')
        require(r['mv_ok'] in ('0','1') and r['mv_tie'] in ('0','1'),'binary')
        if int(r['mv_n'])==0:
            require(r['mv_cost']==r['mv_ok']==r['mv_tie']=='0','empty')
        grouped[q][i] = r
    totals = Counter()
    probs = []
    for d in diag:
        seq = grouped[d['qid']]
        require(len(seq)==500,'trial count')
        require(all(d[k]==NA for k in ('CC','CW','WC','WS','WO','pc_pool','regen_sum',
                                       'regen_n','pc_drop','no_regen')),'unexpected pairs')
        require(int(d['mv_pool'])+int(d['mv_drop'])==int(d['slots']),'pool')
        require(sum(int(d['mv_'+s]) for s in ('missing','null','parse','unknown','nonpositive'))
                ==int(d['mv_drop']),'exclusions')
        for k in ['mv_ok','mv_tie','mv_cost','mv_n']:
            n = sum(int(x[k]) for x in seq.values())
            require(n==int(d[k]),'repeat vs diagnostics '+k)
            totals[k] += n
        probs.append(int(d['mv_ok'])/500)
    return dict(N=max(int(d['slots']) for d in diag),
                init=sum(int(d['init_sum']) for d in diag)/sum(int(d['init_n']) for d in diag),
                mv_acc=math.fsum(probs)/30,
                mv_ci=2*math.sqrt(math.fsum(p*(1-p) for p in probs)/(500*900)),
                mv_mean_tokens=totals['mv_cost']/15000, mv_n_samples=totals['mv_n']/15000)


def display(k, val):
    if k in ('init','regen','N'):
        return str(int(round(val)))
    if k in ('rC','rW','D'):
        return f'{100*val:.1f}'
    return f'{val:.3f}'


def verdict(cfg, values, ref):
    require(cfg['members']['regen'] is None, 'not this frozen partial release')
    results = {}
    for k,v in values.items():
        if k in cfg['paper']:
            results[k+'_paper'] = display(k,v)==cfg['paper'][k]
        if k.startswith('mv_'):
            field = k[3:]
            results[k+'_reference'] = round(v,cfg['precision'][field])==ref['entries']['standard_mv'][field]
    results['meta'] = ref['meta']==cfg['meta']
    # 必要输入缺失具有优先级，无论局部是否吻合。
    return '未完成', results


def main():
    values = recompute()
    cfg = json.loads((R/'protocol.json').read_bytes())
    ref = json.loads((R/'inputs.json').read_bytes())['reference']
    status, result = verdict(cfg,values,ref)
    rows = {r['metric']:r for r in load('summary.csv')}
    require(set(values)=={k for k,row in rows.items() if row['computed']!=NA},'metric set')
    for k,x in values.items():
        for field in ['computed','independent','public']:
            require(abs(float(rows[k][field])-x)<=1e-10,'metric '+k)
    checks = json.loads((R/'checks.json').read_bytes())
    require(status==checks['status'] and result==checks['partial_verdict'],'verdict')
    print(json.dumps(dict(status=status,metrics=values,local_checks=result),ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
