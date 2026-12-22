"""PLAN-B 001. 只重放给定条件。所有原始值及选择轨迹均留在忽略目录。"""
from collections import Counter
from datetime import datetime, timedelta, timezone
from itertools import zip_longest
from pathlib import Path
import csv
import hashlib
import json
import random
import secrets
import time
import zipfile

import numpy as np

P = Path('.private/001')
R = Path('reports/001')
Z = P / 'prefix-consistency-data.zip'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, obj):
    with path.open('x', encoding='utf8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def table(path, rows):
    with path.open('x', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def cost(a):
    return a[1] if a and len(a) >= 2 and isinstance(a[1], (float, int)) else None


def reason(a, transition=False):
    if not a:
        return 'missing'
    if a[0] is None:
        return 'null'
    if a[0] == 'PARSE_FAILED':
        return 'parse'
    x = cost(a)
    if x is None:
        return 'unknown'
    if (x if transition else int(x)) <= 0:
        return 'nonpositive'
    return 'ok'


def classify(a, b, gold):
    if a == gold:
        return 'CC' if b == gold else 'CW'
    return 'WC' if b == gold else ('WS' if a == b else 'WO')


def features(plain, init, regen):
    # 只用于合成测试。正式输入缺 x1，正式路径禁止加载续答。
    # 不压缩原槽位。两个统计口径分别判断可用性。
    base = plain['all_answers']
    mv, pc = {}, {}
    parents = regen['all_answers']
    children = regen['regen_answers']
    first = [g[0] if g else None for g in children]
    if any(len(g) > 1 for g in children):
        raise ValueError('not x1')
    states = Counter()
    causes = []
    for i, a in enumerate(init['all_answers']):
        if reason(a) == 'ok':
            mv[i] = (int(cost(a)), (str(a[0]),))
    for i, a in enumerate(parents):
        b = first[i] if i < len(first) else None
        if reason(a, True) == reason(b, True) == 'ok':
            states[classify(str(a[0]), str(b[0]), str(regen['gold_answer']))] += 1
        if reason(a) == reason(b) == 'ok':
            pc[i] = (int(cost(a))+int(cost(b)), (str(a[0]), str(b[0])))
        causes.append([i, reason(a), reason(b), cost(a), cost(b)])
    d = {k: states[k] for k in ('CC', 'CW', 'WC', 'WS', 'WO')}
    d.update(slots=len(base), mv_slots=len(init['all_answers']), parents=len(parents),
             regen_slots=len(children), no_regen=sum(not g for g in children)
             + max(0, len(parents)-len(children)), mv_pool=len(mv), pc_pool=len(pc),
             mv_drop=len(init['all_answers'])-len(mv), pc_drop=len(parents)-len(pc),
             excluded_C=int(d['CC']+d['CW'] == 0),
             excluded_W=int(d['WC']+d['WS']+d['WO'] == 0))
    for tag, arr in [('init', base), ('regen', [r for g in children for r in g])]:
        values = [a[1] for a in arr if a and len(a) >= 2 and a[1] is not None]
        d[tag+'_sum'], d[tag+'_n'] = sum(values), len(values)
    for tag, arr in [('mv', init['all_answers']), ('parent', parents), ('child', first)]:
        counts = Counter(reason(a) for a in arr)
        for k in ('missing','null','parse','unknown','nonpositive'):
            d[tag+'_'+k] = counts[k]
        d[tag+'_unknown_cost'] = sum(cost(a) is None for a in arr)
        d[tag+'_zero'] = sum(cost(a) == 0 for a in arr)
        d[tag+'_parse_flag'] = sum(bool(a) and a[0] == 'PARSE_FAILED' for a in arr)
    for tag, arr, pool in [('mv', init['all_answers'], mv), ('pc', parents, pc)]:
        parts = [(a,) for a in arr] if tag == 'mv' else list(zip_longest(parents, first))
        excluded = [cost(x) for i, group in enumerate(parts) if i not in pool for x in group]
        d[tag+'_excluded_known'] = sum(x for x in excluded if x is not None)
        d[tag+'_excluded_unknown'] = excluded.count(None)
        known = sum(cost(a) for g in parts for a in g if cost(a) is not None)
        if known != sum(t[0] for t in pool.values()) + d[tag+'_excluded_known']:
            raise ValueError('cost balance')
    return d, mv, pc, causes


def draw(rng, pool, n, budget, chunk=65536):
    keys = list(pool)
    spent, accepted, stop = 0, [], None
    for start in range(0, n, chunk):
        picks = rng.choices(range(len(keys)), k=min(chunk, n-start))
        if stop is not None:
            continue
        for j in picks:
            slot = keys[j]
            fee = pool[slot][0]
            if spent + fee > budget:
                stop = slot
                break
            accepted.append(slot)
            spent += fee
    return accepted, stop, spent


def decide(pool, slots, exponent):
    scores = {}
    for slot in slots:
        a = pool[slot][1]
        for ans, freq in Counter(a).items():
            scores[ans] = scores.get(ans, 0.) + (freq/len(a))**exponent
    winner = max(scores, key=scores.get) if scores else None
    tie = bool(scores) and list(scores.values()).count(scores[winner]) > 1
    return dict(winner=winner, tie=int(tie), votes=scores)


def order(data, stream):
    return sorted(data) if stream == 'mv' else list(data)


def macro(rows):
    eligible = [d for d in rows if not (d['excluded_C'] or d['excluded_W'])]
    c = float(np.mean([d['CC']/(d['CC']+d['CW']) for d in eligible]))
    w = float(np.mean([d['WS']/(d['WC']+d['WS']+d['WO']) for d in eligible]))
    return dict(rC=c, rW=w, D=c-w, AUROC=(1+c-w)/2, Qstar=len(eligible))


def summarize(rows, trials):
    out = dict(N=max(d['slots'] for d in rows),
               init=sum(d['init_sum'] for d in rows)/sum(d['init_n'] for d in rows))
    probs = np.array([d['mv_ok'] for d in rows], dtype=float)/trials
    out['mv_acc'] = float(probs.mean())
    out['mv_ci'] = float(2*np.sqrt(np.sum(probs*(1-probs))/(trials*len(rows)**2)))
    for field, col in [('mean_tokens','cost'),('n_samples','n')]:
        out['mv_'+field] = float(np.mean(np.array([d['mv_'+col] for d in rows])/trials))
    return out


def extract(cfg):
    if sha(Z) != cfg['zip_sha256']:
        raise ValueError('archive hash')
    with zipfile.ZipFile(Z) as z:
        target = 'data-self-judge/gpt-oss-20b_aime2025_jsonl/'
        names = [n for n in z.namelist() if n.startswith(target)]
        for suffix, required in [('_init.jsonl',[target+'_init.jsonl']),
                                 ('_init_semantic.jsonl',[]),('_rm25pct_full_x1.jsonl',[]),
                                 ('/wmv_result.json',[target+'wmv_result.json'])]:
            if [n for n in names if n.endswith(suffix)] != required:
                raise ValueError('frozen input set changed')
        dst = P/'plain.jsonl'
        with dst.open('xb') as f:
            f.write(z.read(target+'_init.jsonl'))
    hashes = {'plain':sha(dst)}
    write(P/'raw_hashes.json', hashes)
    return hashes


def unique(items):
    obj = dict(items)
    if len(items) != len(obj):
        raise ValueError('duplicate JSON key')
    return obj


def read(path):
    indexed = {}
    with path.open(encoding='utf8') as f:
        for line in f:
            row = json.loads(line, object_pairs_hook=unique)
            k = row['problem_num']
            if k in indexed:
                raise ValueError('duplicate problem')
            indexed[k] = row
    return indexed


def init_only(record):
    arr = record['all_answers']
    pool = {i:(int(cost(a)),(str(a[0]),)) for i,a in enumerate(arr) if reason(a)=='ok'}
    vals = [a[1] for a in arr if a and len(a)>1 and a[1] is not None]
    reasons = [reason(a) for a in arr]
    drop = [cost(a) for i,a in enumerate(arr) if i not in pool]
    d = dict(slots=len(arr),init_sum=sum(vals),init_n=len(vals),mv_pool=len(pool),
             mv_drop=len(drop),mv_excluded_known=sum(v for v in drop if v is not None),
             mv_excluded_unknown=drop.count(None),mv_zero=sum(cost(a)==0 for a in arr),
             mv_unknown_cost=sum(cost(a) is None for a in arr),
             mv_missing_field=sum(not a or len(a)<2 for a in arr),
             mv_parse_flag=sum(bool(a) and a[0]=='PARSE_FAILED' for a in arr))
    for k in ('missing','null','parse','unknown','nonpositive'):
        d['mv_'+k] = reasons.count(k)
    if d['init_sum'] != sum(t[0] for t in pool.values()) + d['mv_excluded_known']:
        raise ValueError('cost conservation')
    return d,pool,reasons


PC_COLUMNS = ['linear_ok','linear_tie','cubic_ok','cubic_tie','pc_cost','pc_n','same_win','both_none']


def run():
    start = time.perf_counter()
    cfg = json.loads((R/'protocol.json').read_bytes())
    for f, h in cfg['frozen'].items():
        if sha(Path(f)) != h:
            raise ValueError('freeze')
    if sha(R/'protocol.json') != sha(P/'snapshot/protocol.json'):
        raise ValueError('protocol')
    files = extract(cfg)
    data = read(P/'plain.jsonl')
    check = dict(start=now(), count=len(data), duplicates=0, files=files,
                 pc_pairing=None, gold_types=dict(Counter(type(x['gold_answer']).__name__
                                                        for x in data.values())))
    write(P/'audit.json', check)
    if len(data)!=cfg['questions']:
        raise ValueError('incomplete keys')
    anon = {k: secrets.token_hex(8) for k in data}
    if len(set(anon.values())) != len(anon):
        raise ValueError('id collision')
    write(P/'mapping.json', [[anon[q],q] for q in data])
    pools, ds, full = {}, {}, {}
    for q, record in data.items():
        d, pool, reasons = init_only(record)
        pools[q] = pool
        ds[q] = {'qid':anon[q], **d}
        full[anon[q]] = dict(gold=record['gold_answer'], mv=pool, mv_reasons=reasons)
    write(P/'pools.json', full)
    if not all(pools.values()):
        write(P/'partial.json', list(ds.values()))
        raise ValueError('empty pool')
    ntr = cfg['trials']
    trials = {}
    rng = random.Random(cfg['seeds']['mv'])
    limits = {q:max(cfg['grid_max']//min(v[0] for v in pool.values()),1)
              for q,pool in pools.items()}
    print('MV RNG draws',sum(limits.values())*ntr,flush=True)
    with (P/'mv_trace.jsonl').open('x',encoding='utf8') as log, \
         (P/'mv_rng.jsonl').open('x',encoding='utf8') as states:
        for t in range(1,ntr+1):
            print(json.dumps(rng.getstate()),file=states)
            for q in order(data,'mv'):
                pool = pools[q]
                slots, stop, spent = draw(rng,pool,limits[q],cfg['budget'])
                votes = decide(pool,slots,1)
                win = votes['winner']
                votes['ok'] = int(win is not None and win==data[q]['gold_answer'])
                row = dict(qid=anon[q],trial=t,mv_ok=votes['ok'],mv_tie=votes['tie'],
                           mv_cost=spent,mv_n=len(slots))
                trials[q,t] = row
                trace = dict(qid=anon[q],trial=t,draws=limits[q],slots=slots,stop=stop,
                             stop_cost=pool[stop][0] if stop is not None else None,
                             cost=spent,result={'mv':votes})
                print(json.dumps(trace,ensure_ascii=False),file=log)
        print(json.dumps(rng.getstate()),file=states)
    ordered = sorted(data,key=anon.get)
    for q in ordered:
        for col in ('mv_ok','mv_tie','mv_cost','mv_n'):
            ds[q][col] = sum(trials[q,t][col] for t in range(1,ntr+1))
        for col in ['CC','CW','WC','WS','WO','regen_sum','regen_n','pc_pool','pc_drop',
                    'no_regen',*PC_COLUMNS]:
            ds[q][col] = 'NA'
    for row in trials.values():
        row.update(dict.fromkeys(PC_COLUMNS,'NA'))
    table(P/'diagnostics.csv',[ds[q] for q in ordered])
    table(P/'repeat.csv',[trials[q,t] for q in ordered for t in range(1,ntr+1)])
    summary = summarize([ds[q] for q in sorted(data)],ntr)
    write(P/'self.json',summary)
    items = ['self.json','audit.json','raw_hashes.json','mapping.json','pools.json',
             'diagnostics.csv','repeat.csv','mv_trace.jsonl',
             'mv_rng.jsonl']
    write(P/'locked.json',dict(locked=now(),command=cfg['commands']['main'],
          protocol=sha(R/'protocol.json'), files={f:sha(P/f) for f in items},
          wall_s=time.perf_counter()-start, cpu_s=time.process_time()))
    print(summary)


if __name__ == '__main__':
    run()
