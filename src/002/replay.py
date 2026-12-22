"""一次正式回放。x3 中只有第一条参与分组，后两条仅计新增长度。"""
from collections import Counter
import csv
from itertools import zip_longest
import json
import math
import random
import secrets
import stat
from zipfile import ZipFile
import numpy as np
from storage import OLD, P, D, ZIP, ROOT, now, sha, digest, save, read, require, frozen, lock

NA = 'NA'
CASES = ['both_ok','G','H','wrong_same','wrong_diff','none']
REASONS = ['absent','empty','null','parse','no_length','bad_length','nonpos','int_zero']
FIELDS = ['groups','unique_slots','agree','parent_cost','regen_cost','cost',
          'L_ok','C_ok','L_tie','C_tie','switch','strict_switch']


def select(names):
    def matches(s):
        return [n for n in names if n.startswith(ROOT) and n.endswith(s)]
    require(not matches('_rm25pct_full_x1.jsonl') and not matches('_init_semantic.jsonl'),
            'input structure changed')
    require(matches('_init.jsonl')==[ROOT+'_init.jsonl'] and
            matches('/wmv_result.json')==[ROOT+'wmv_result.json'],'nonunique source')
    chosen = matches('_rm25pct_full_x3.jsonl')
    require(len(chosen)==1,'x3 must be unique')
    return chosen[0]


def parse_lines(raw):
    def unique(items):
        obj = dict(items)
        require(len(items)==len(obj),'duplicate JSON field')
        return obj
    records = {}
    for line in raw.splitlines():
        rec = json.loads(line,object_pairs_hook=unique)
        q = rec['problem_num']
        require(q not in records,'duplicate question key')
        records[q] = rec
    return records


def align(plain, regen):
    require(plain.keys()==regen.keys(),'question set')
    pairs = []
    for q, item in plain.items():
        rec = regen[q]
        require(type(q)==type(rec['problem_num']) and type(item['gold_answer']) is str and
                type(rec['gold_answer']) is str and item['gold_answer']==rec['gold_answer'],
                'identity or gold conflict')
        pairs.append((q,item,rec))
    return pairs


def mapping(plain):
    try:
        manifest = OLD/'locked.json'
        require(sha(manifest)==read(D/'inputs.json')['locks']['manifest_sha256'],'manifest')
        require(sha(OLD/'mapping.json')==read(manifest)['files']['mapping.json'],'mapping')
        with (D/'diagnostics.csv').open() as f:
            public = {r['qid'] for r in csv.DictReader(f)}
        pairs = read(OLD/'mapping.json')
        result = {q:key for key,q in pairs}
        require(len(pairs)==len(public)==len(result)==30 and result.keys()==plain.keys()
                and set(result.values())==public,'map coverage')
        return result, True
    except (ValueError, KeyError, OSError, TypeError):
        return {q:secrets.token_hex(8) for q in plain}, False


def length(a):
    return a[1] if a and len(a)>1 else None


def why(a, vote=True):
    if a is None:
        return 'absent'
    if not a:
        return 'empty'
    if a[0] is None:
        return 'null'
    if a[0]=='PARSE_FAILED':
        return 'parse'
    t = length(a)
    if t is None:
        return 'no_length'
    if not isinstance(t,(int,float)) or not math.isfinite(t):
        return 'bad_length'
    if t<=0:
        return 'nonpos'
    return 'int_zero' if vote and int(t)==0 else 'ok'


def lengths(d, tag, values):
    v = [n for n in values if n is not None]
    require(all(isinstance(n,(int,float)) and math.isfinite(n) for n in v),'length anomaly')
    d[tag+'_sum'],d[tag+'_n'] = sum(v),len(v)
    d[tag+'_mean'] = sum(v)/len(v) if v else NA
    d[tag+'_missing'] = len(values)-len(v)
    d[tag+'_nonpos'] = sum(x<=0 for x in v)
    d[tag+'_fractional'] = sum(x!=int(x) for x in v)


def compare_slots(a,b):
    def field(x,j):
        return (type(x[j]),x[j]) if x and len(x)>j else (None,)
    return [sum(field(x,j)!=field(y,j) for x,y in zip_longest(a,b)) for j in (0,1)]


def auc(scores):
    positive, negative = scores
    if not positive or not negative:
        return NA
    return sum((p>n)+.5*(p==n) for p in positive for n in negative)/(len(positive)*len(negative))


def inspect(item, rec):
    original, parents, subs = item['all_answers'],rec['all_answers'],rec['regen_answers']
    gold = str(rec['gold_answer'])
    require(len(subs)<=len(parents) and all(isinstance(g,list) and len(g)<=3 for g in subs),
            'ambiguous slot geometry')
    da,dt = compare_slots(original,parents)
    d = dict(init_slots=len(original),parents=len(parents),regen_slots=len(subs),
             length_gap=abs(len(original)-len(parents)),answer_mismatch=da,token_mismatch=dt,
             missing_slots=len(parents)-len(subs),meta_present=0,meta_mismatch=0,
             init_invalid=sum(why(a)!='ok' for a in original))
    lengths(d,'init',[length(a) for a in original])
    lengths(d,'ALL',[length(r) for g in subs for r in g])
    lengths(d,'FIRST',[length(g[0]) for g in subs if g])
    counts = Counter()
    pool, local, scores = {},[],([],[])
    for i,a in enumerate(parents):
        g = subs[i] if i<len(subs) else []
        first = g[:1]
        b = first[0] if first else None
        meta = b[4] if b and len(b)>4 else None
        counts['arity'+str(len(g))] += 1
        if meta is not None:
            d['meta_present'] += 1
            d['meta_mismatch'] += int(meta!=length(a))
        pa,pb = why(a),why(b)
        counts['parent_'+pa] += 1
        counts['first_'+pb] += 1
        valid = pa==pb=='ok'
        transition = why(a,False)==why(b,False)=='ok'
        counts['set_diff'] += int(valid!=transition)
        cell = NA
        if valid or transition:
            x,y = str(a[0]),str(b[0])
        if transition:
            cell = ('CC' if y==gold else 'CW') if x==gold else (
                'WC' if y==gold else 'WS' if x==y else 'WO')
            counts[cell] += 1
            scores[int(x!=gold)].append(1. if x==y else .5)
        if valid:
            pool[i] = (x,y,int(length(a)),int(length(b)))
        else:
            counts['drop_parent' if pa!='ok' else 'drop_first'] += 1
            for v in (a,b):
                if length(v) is None:
                    counts['excluded_unknown'] += 1
                else:
                    counts['excluded_known'] += length(v)
        local.append(dict(slot=i,arity=len(g),parent=a[:2] if a else a,first=b[:2] if b else b,
                          parent_length_meta=meta,lengths=[length(r) for r in g],
                          parent_status=pa,first_status=pb,cell=cell))
    for k in ['CC','CW','WC','WS','WO','arity0','arity1','arity2','arity3','set_diff',
              'drop_parent','drop_first','excluded_known','excluded_unknown'] + [
              side+'_'+r for side in ['parent','first'] for r in REASONS]:
        d[k] = counts[k]
    d.update(C=len(scores[0]),W=len(scores[1]),auc=auc(scores),pool=len(pool),
             empty_pool=int(not pool),paired=len(scores[0])+len(scores[1]))
    d['rC'] = d['CC']/d['C'] if d['C'] else NA
    d['rW'] = d['WS']/d['W'] if d['W'] else NA
    d['qstar'] = int(d['C']>0 and d['W']>0)
    lengths(d,'VALID',[v[3] for v in pool.values()])
    d['valid_parent_sum'] = sum(v[2] for v in pool.values())
    d['known_total'] = sum(length(a) for a in parents if length(a) is not None)+d['FIRST_sum']
    d['conversion_delta'] = sum(length(parents[i])+length(subs[i][0])-v[2]-v[3]
                                for i,v in pool.items())
    require(len(pool)+d['drop_parent']+d['drop_first']==len(parents) and
            d['known_total']==d['valid_parent_sum']+d['VALID_sum']+d['excluded_known']+
            d['conversion_delta'],'group or cost balance')
    return d,pool,local


def choose(rng,pool,n,budget):
    keys = list(pool)
    used,paid,over = 0,[],None
    picks = rng.choices(range(len(keys)),k=n)
    for j in picks:
        i = keys[j]
        cost = pool[i][2]+pool[i][3]
        if used+cost>budget:
            over = [i,cost]
            break
        paid.append(i)
        used += cost
    return paid,over


def vote(pool, paid):
    tables = {'L':{},'C':{}}
    same = a_cost = b_cost = 0
    for i in paid:
        x,y,a,b = pool[i]
        same += int(x==y)
        a_cost += a
        b_cost += b
        for m,split in [('L',.5),('C',.125)]:
            scores = tables[m]
            for ans in ((x,) if x==y else (x,y)):
                scores[ans] = scores.get(ans,0.)+(1. if x==y else split)
    result = dict(groups=len(paid),unique_slots=len(set(paid)),agree=same,
                  distinct=len(tables['L']),parent_cost=a_cost,regen_cost=b_cost,cost=a_cost+b_cost)
    winners = {}
    for m,scale in [('L',2),('C',8)]:
        table = tables[m]
        points = sorted(table.values(),reverse=True)
        winners[m] = max(table,key=table.get) if table else None
        top = points.count(points[0]) if points else 0
        result[m+'_top'] = top
        result[m+'_tie'] = int(top>1)
        result[m+'_scale'] = scale
        result[m+'_gap'] = int((points[0]-points[1])*scale) if len(points)>1 else NA
    return result,winners,tables


def evaluate(result,winners,gold):
    r = dict(result)
    a,b = winners['L'],winners['C']
    require((a is None)==(b is None),'one-sided abstention')
    r.update(L_ok=int(a is not None and a==gold),C_ok=int(b is not None and b==gold),
             same_win=int(a is not None and a==b),no_answer=int(a is None),switch=int(a!=b))
    r['strict_switch'] = int(a!=b and not (r['L_tie'] or r['C_tie']))
    r['case'] = ('none' if a is None else 'both_ok' if a==b==gold else 'G' if b==gold
                 else 'H' if a==gold else 'wrong_same' if a==b else 'wrong_diff')
    return r


def summarize(ds):
    eligible = [d for d in ds if d['qstar']]
    out = dict(Qstar=len(eligible),N=max(d['init_slots'] for d in ds))
    for k in ['rC','rW','auc']:
        out[k] = float(np.mean([d[k] for d in eligible])) if eligible else None
    out['D'] = out['rC']-out['rW'] if eligible else None
    for k in ['init','ALL','FIRST','VALID']:
        n = sum(d[k+'_n'] for d in ds)
        out[k] = sum(d[k+'_sum'] for d in ds)/n if n else None
    for m in ['L','C']:
        h = np.array([d[m+'_ok'] for d in ds])/500
        out[m+'_acc'] = float(h.mean())
        out[m+'_ci'] = float(2*np.sqrt(np.sum(h*(1-h))/(500*len(ds)**2)))
    for k in ['cost','groups','parent_cost','regen_cost']:
        out[k] = float(np.mean(np.array([d[k] for d in ds])/500))
    return out


def csv_save(name,rows):
    with (P/name).open('x',newline='',encoding='utf8') as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def main():
    cfg = frozen()
    require(read(P/'tests.json')['ok'],'test gate')
    (P/'started').open('x').close()
    with ZipFile(ZIP) as z:
        name = select(z.namelist())
        plain_raw = z.read(ROOT+'_init.jsonl')
        require(digest(plain_raw)==cfg['plain_sha256'],'plain hash')
        raw = z.read(name)
    plain = parse_lines(plain_raw)
    regen = parse_lines(raw)
    pairs = align(plain,regen)
    require(len(pairs)==cfg['Q'],'Q')
    ids,cross = mapping(plain)
    require(len(set(ids.values()))==len(ids),'qid collision')
    save(P/'mapping.json',[[ids[q],q] for q in plain])
    save(P/'audit.json',dict(opened=now(),member=name,x3_sha256=digest(raw),x3_bytes=len(raw),
         keys=len(plain),same_order=list(plain)==list(regen),duplicates=0,gold_type='str',
         cross=cross,source=cfg['plain_sha256']))
    pools, per, slots = {},{},{}
    for q,item,rec in pairs:
        d,pool,local = inspect(item,rec)
        pools[q] = pool
        per[q] = dict(qid=ids[q],cross=int(cross),**d)
        slots[ids[q]] = dict(gold=item['gold_answer'],slots=local,pool=pool)
    save(P/'slots.json',slots)
    rng = random.Random(cfg['seed'])
    ns = {q:max(cfg['grid_max']//min(a+b for x,y,a,b in g.values()),1) if g else 0
          for q,g in pools.items()}
    print('PC draws',sum(ns.values())*cfg['T'],flush=True)
    trials = {q:[] for q in plain}
    with (P/'states.jsonl').open('x') as states,(P/'trace.jsonl').open('x',encoding='utf8') as log:
        for t in range(1,cfg['T']+1):
            print(json.dumps(rng.getstate()),file=states)
            for q in plain:
                pool = pools[q]
                paid,over = choose(rng,pool,ns[q],cfg['budget']) if pool else ([],None)
                result,winners,tables = vote(pool,paid)
                row = dict(qid=ids[q],trial=t,**evaluate(result,winners,plain[q]['gold_answer']))
                trials[q].append(row)
                trace = dict(row=row,paid=paid,overflow=over,n=ns[q],winners=winners,
                             tables=tables,first_seen=list(tables['L']))
                print(json.dumps(trace,ensure_ascii=False),file=log)
        print(json.dumps(rng.getstate()),file=states)
    for q,d in per.items():
        rs = trials[q]
        for k in FIELDS:
            d[k] = sum(r[k] for r in rs)
        for k in CASES:
            d[k] = sum(r['case']==k for r in rs)
        d['net'] = d['C_ok']-d['L_ok']
        d['draws'] = ns[q]*cfg['T']
    ordered = sorted(per,key=ids.get)
    csv_save('repeat.csv',[r for q in ordered for r in trials[q]])
    csv_save('diagnostics.csv',[per[q] for q in ordered])
    metrics = summarize(list(per.values()))
    save(P/'metrics.json',metrics)
    lock('main',['mapping.json','audit.json','slots.json','states.jsonl','trace.jsonl',
                 'repeat.csv','diagnostics.csv','metrics.json','tests.json'],cfg['commands']['main'])
    print(metrics)


if __name__=='__main__':
    main()
