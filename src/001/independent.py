"""从相同原始文件独立重建。未导入主程序。按原始槽位复核每次截止和所有计票。"""
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import random

P = Path('.private/001')
ctx = {}
counts = Counter()


def check(kind, actual, expected, tol=False):
    good = abs(actual-expected) <= 1e-10 if tol else actual == expected
    if not good:
        with (P/'first_counterexample.json').open('x',encoding='utf8') as f:
            json.dump([ctx, kind, actual, expected], f, ensure_ascii=False)
        raise ValueError(kind)
    counts[kind] += 1


def load(role):
    f = P/(role+'.jsonl')
    check('raw hash',hashlib.sha256(f.read_bytes()).hexdigest(),raw[role])
    rows = [json.loads(s) for s in f.read_bytes().splitlines()]
    d = {r['problem_num']:r for r in rows}
    check('unique',len(d),len(rows))
    return d


def usable(pair, voting=True):
    if pair is None or len(pair)<2 or pair[0] in (None,'PARSE_FAILED'):
        return False
    v = pair[1]
    return isinstance(v,(int,float)) and (int(v) if voting else v)>0


def count(groups, exponent):
    # 对首次登记的原序列作直接计数，不使用按组浮点权重。
    occ = Counter(x for g in groups for x in g)
    pairs = Counter(g[0] for g in groups if len(g)==2 and g[0]==g[1])
    integer = {a:n+(6*pairs[a] if exponent==3 else 0) for a,n in occ.items()}
    scale = {0:1,1:2,3:8}[exponent]
    top = max(integer.values(),default=None)
    tied = [a for a in integer if integer[a]==top]
    return (tied[0] if tied else None,int(len(tied)>1),{a:v/scale for a,v in integer.items()})


def main():
    global raw
    raw = json.loads((P/'raw_hashes.json').read_bytes())
    base = load('plain')
    src = base
    mapping = dict(json.loads((P/'mapping.json').read_bytes()))
    ids = {v:k for k,v in mapping.items()}
    check('keys',sorted(ids),sorted(src))
    check('Q',len(ids),30)
    with (P/'diagnostics.csv').open() as f:
        diag = {x['qid']:x for x in csv.DictReader(f)}
    with (P/'repeat.csv').open() as f:
        repeats = {(x['qid'],int(x['trial'])):x for x in csv.DictReader(f)}
    check('repeat coverage',len(repeats),15000)
    saved = json.loads((P/'pools.json').read_bytes())
    pools = {}
    totals = Counter()
    for q, source in src.items():
        key = ids[q]
        ctx.update(qid=key)
        d = diag[key]
        A = source['all_answers']
        check('slots',len(A),int(d['slots']))
        vals = [p[1] for p in A if p and len(p)>1 and p[1] is not None]
        for suffix,val in [('_sum',sum(vals)),('_n',len(vals))]:
            check('length'+suffix,val,int(d['init'+suffix]))
            totals['init'+suffix] += val
        mv = {i:[int(v[1]),[str(v[0])]] for i,v in enumerate(A) if usable(v)}
        check('pool',mv,{int(k):v for k,v in saved[key]['mv'].items()})
        check('pool size',len(mv),int(d['mv_pool']))
        check('excluded',sum(vals)-sum(i[0] for i in mv.values()),int(d['mv_excluded_known']))
        check('unknown',len(A)-len(vals),int(d['mv_excluded_unknown']))
        pools[q] = mv
    targets = dict(N=max(len(rec['all_answers']) for rec in base.values()),
                   init=totals['init_sum']/totals['init_n'])
    stream, methods, seq, seed = 'mv',{'mv':0},sorted(src),42
    sums = {m:Counter() for m in methods}
    cost = size = 0
    rng = random.Random(seed)
    lines = (P/(stream+'_trace.jsonl')).open(encoding='utf8')
    states = (P/(stream+'_rng.jsonl')).open()
    for trial in range(1,501):
        check('rng prior',json.dumps(rng.getstate()),next(states).strip())
        for q in seq:
            key = ids[q]
            ctx.update(qid=key,trial=trial,stream=stream)
            row = repeats[key,trial]
            t = json.loads(next(lines))
            check('sequence',[t['qid'],t['trial']],[key,trial])
            pool = pools[q]
            n = max(1,10000000//min(v[0] for v in pool.values()))
            check('draw count',t['draws'],n)
            paid = t['slots']
            stop = t['stop']
            prefix = paid+([] if stop is None else [stop])
            # 等权 choices 的独立实现。尾段只消耗随机数，比较下一试次的完整状态。
            keys = list(pool)
            expected = [keys[int(rng.random()*len(pool))] for _ in prefix]
            check('sample prefix',prefix,expected)
            for _ in range(n-len(prefix)):
                rng.random()
            fee = sum(pool[j][0] for j in paid)
            check('boundary',fee<=250000 and len(prefix)<=n and
                  (len(paid)==n if stop is None else fee+pool[stop][0]>250000),True)
            check('stop cost',t['stop_cost'],pool[stop][0] if stop is not None else None)
            cost += fee
            size += len(paid)
            for m,exp in methods.items():
                ctx.update(method=m)
                choice,tie,votes = count([pool[j][1] for j in paid],exp)
                ok = int(choice is not None and src[q]['gold_answer']==choice)
                sums[m][key] += ok
                stored = t['result'][m]
                check('winner',choice,stored['winner'])
                check('votes',votes,stored['votes'])
                check('correct',[ok,ok],[stored['ok'],int(row[m+'_ok'])])
                check('tie',[tie,tie],[stored['tie'],int(row[m+'_tie'])])
                check('fee',[fee,fee],[t['cost'],int(row[stream+'_cost'])])
                check('units',len(paid),int(row[stream+'_n']))
    check('rng final',json.dumps(rng.getstate()),next(states).strip())
    check('eof',lines.read()+states.read(),'')
    lines.close()
    states.close()
    for m,hits in sums.items():
        targets[m+'_acc'] = sum(hits.values())/15000
        targets[m+'_ci'] = 2*math.sqrt(sum(h*(500-h) for h in hits.values())/(500**3*900))
        targets[m+'_mean_tokens'] = cost/15000
        targets[m+'_n_samples'] = size/15000
    primary = json.loads((P/'self.json').read_bytes())
    check('metric keys',sorted(primary),sorted(targets))
    for k,v in targets.items():
        check('unrounded',v,primary[k],True)
    with (P/'independent.json').open('x') as f:
        json.dump(dict(counts=dict(counts),metrics=targets),f,indent=2)
    print(dict(counts))


if __name__ == '__main__':
    main()
