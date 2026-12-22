"""Offline rebuild from public trial shards + pool only. Exact rational statistics."""
from collections import defaultdict,Counter
import csv,io
from pathlib import Path
from fractions import Fraction as Q
from math import sqrt,lcm

ROOT = Path('reports/004')
METHODS = 'MIPLCTE'
PAIRS = 'I-M P-I L-P L-I C-L L-M C-M C-I T-L E-T C-E D'.split()
CATEGORIES = ['11','01','10','00']


def check(value):
    if not value:
        raise ValueError('public invariant')


def encode(data):
    f = io.StringIO()
    out = csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
    out.writeheader()
    out.writerows(data)
    return f.getvalue().encode('utf8')


def validate(r,pool):
    for k in 'MIG':
        n = r[k+'_n']
        check(0<=r[k+'_unique']<=min(n,int(pool['V' if k=='M' else 'W']))
              and r[k+'_empty']==(not n) and r[k+'_remain']>=0
              and r[k+'_parent']+r[k+'_child']+r[k+'_remain']==250000)
    check(r['G_n']<=r['I_n'] and r['G_parent']<=r['I_parent']
          and r['dg']<=r['agree']<=r['G_n'] and r['dg']<=r['P_cg']<=r['L_cg'])
    for m in METHODS:
        top = r[m+'_top']
        k = m if m in 'MIP' else 'L'
        check(0<=r[m+'_F']<=r[m+'_in']<=r[k+'_O']<=1 and
              (top>=2 or r[m+'_in']==r[m+'_F']) and top<=r[k+'_distinct'])
        if m in 'MIPL':
            check(r[m+'_O']==(r[m+'_cg']>0))
            wrong = r[m+'_wrong']
            check((wrong=='NA')==(r[m+'_wtie']==0))
            check(r[m+'_in']==int(r[m+'_cg']>0 and (wrong=='NA' or r[m+'_cg']>=wrong)))
            check(top==r[m+'_in']+(r[m+'_wtie'] if wrong!='NA' and r[m+'_cg']<=wrong else 0))
    check(r['L_tie']==int(r['L_top']>1) and r['T_top']<=r['L_top'] and
          r['T_in']<=r['L_in'] and (r['L_tie'] or not r['LT_flip']))
    if pool['V']==pool['W']:
        check(all(r['M_'+k]==r['I_'+k] for k in 'n unique parent remain cg in F top'.split())
              and r['MI_set']==r['MI_flip']==0)


def histogram_stats(hist):
    count = sum(hist.values())
    positive = sum((v*n for v,n in hist.items() if v>0),Q())
    negative = sum((v*n for v,n in hist.items() if v<0),Q())
    total = positive+negative
    return dict(n=count,up=sum(n for v,n in hist.items() if v>0),down=sum(n for v,n in hist.items() if v<0),
                positive=positive,negative=negative,total=total,
                squares=sum((v*v*n for v,n in hist.items()),Q()),
                mean=total/count if count else 'NA',pp=float(100*total/count) if count else 'NA')


def joint(counts,pairing):
    combined = {}
    for label,h in counts.items():
        dist = Counter()
        for (i,l),n in h.items():
            check(n>=0)
            dist[l-i] += n
        stats = histogram_stats(dist)
        combined[label] = dict(**stats,I_sum=sum((i*n for (i,l),n in h.items()),Q()),
                               L_sum=sum((l*n for (i,l),n in h.items()),Q()))
    denom = sum(s['n'] for s in combined.values())
    for s in combined.values():
        s.update(denom=denom,proportion=Q(s['n'],denom),contribution=s['total']/denom,
                 contribution_pp=float(100*s['total']/denom))
    return combined


def covering(rows,I,L):
    pair = {c:Counter() for c in CATEGORIES}
    off = {c:Counter() for c in CATEGORIES}
    left,right = Counter(),Counter()
    for r,i,l in zip(rows,I,L):
        oi,ol = r['I_O'],r['L_O']
        pair[str(oi)+str(ol)][i,l] += 1
        left[oi,i] += 1
        right[ol,l] += 1
    for (a,i),u in left.items():
        for (b,l),v in right.items():
            off[str(a)+str(b)][i,l] += u*v
    for c in CATEGORIES:
        off[c].subtract(pair[c])
    return pair,off


def merge_joint(groups):
    result = {c:Counter() for c in CATEGORIES}
    for group in groups:
        for c in CATEGORIES:
            result[c].update(group[c])
    return result


def summarize_question(rows,rule):
    scale = lcm(*(max(r[m+'_top'],1) for r in rows for m in METHODS)) if rule=='U' else 1
    def scores(r):
        if rule=='F':
            return [r[m+'_F'] for m in METHODS]
        return [r[m+'_in']*scale//max(r[m+'_top'],1) for m in METHODS]
    vectors = dict(zip(METHODS,zip(*(scores(r) for r in rows))))
    for pair in PAIRS[:-1]:
        vectors[pair] = [v-w for v,w in zip(vectors[pair[0]],vectors[pair[2]])]
    vectors['D'] = [x-y for x,y in zip(vectors['L-I'],vectors['C-L'])]
    ties = [[],[]]
    for j,r in enumerate(rows):
        ties[r['L_tie']].append(j)
    def hist(seq):
        return Counter({Q(k,scale):v for k,v in Counter(seq).items()})
    metrics = {name:hist(seq) for name,seq in vectors.items()}
    by_tie = {}
    for index,indices in enumerate(ties):
        for name,pair in [('T-L','LT'),('E-T','TE'),('C-E','EC'),('C-L','LC')]:
            by_tie[index,name] = (hist(vectors[name][j] for j in indices),
                                  sum(rows[j][pair+'_flip'] for j in indices),
                                  sum(rows[j][pair+'_set'] for j in indices))
    blocks = {(j//500+1,k):hist(v[j:j+500]) for j in range(0,len(rows),500)
              for k,v in vectors.items()}
    paired,off = covering(rows,[Q(v,scale) for v in vectors['I']],[Q(v,scale) for v in vectors['L']])
    return metrics,by_tie,blocks,paired,off


def budget(rows):
    keys = [k for k in rows[0] if k.endswith(('_n','_unique','_parent','_child','_remain','_empty',
            '_O','_flip','_set','_tie','_distinct')) or k in ('agree','dg')]
    d = dict(n=len(rows))
    for k in keys:
        d[k] = sum(r[k] for r in rows)
    d['fewer_parents'] = d['I_n']-d['G_n']
    d['child_first'] = sum(r['L_O'] and not r['P_O'] for r in rows)
    d['coverage_delta'] = d['L_O']-d['I_O']
    for m in 'MIG':
        d[m+'_repeat_trials'] = sum(r[m+'_unique']<r[m+'_n'] for r in rows)
    return d


def merge(parts):
    values = Counter()
    for v in parts:
        values.update(v)
    return values


def direction(x):
    return int(x>0)-int(x<0)


def build(root=ROOT):
    out = defaultdict(list)
    with (root/'pool.csv').open(encoding='utf8') as f:
        pools = {(r['model'],r['qid']):r for r in csv.DictReader(f)}
    check(len(pools)==60)
    ids = sorted(q for m,q in pools if m=='M14')
    check(len(ids)==30 and ids==sorted(q for m,q in pools if m=='G20'))
    for model in ('M14','G20'):
        paths = sorted((root/'repeat').glob(model+'-*.csv'))
        # Each part holds all four trial blocks in separate files for the same ten questions.
        byrule = {'U':{},'F':{}}
        budgets = {}
        for part in (1,2,3):
            rows = defaultdict(list)
            for block in range(1,5):
                file = root/'repeat'/f'{model}-b{block}-p{part}.csv'
                check(file in paths)
                with file.open(encoding='utf8') as f:
                    for record in csv.DictReader(f):
                        q = record.pop('qid')
                        check(record.pop('model')==model)
                        r = {k:int(v) if v!='NA' else v for k,v in record.items()}
                        check(r['block']==block==(r['trial']-1)//500+1)
                        validate(r,pools[model,q])
                        rows[q].append(r)
            check(sorted(rows)==ids[(part-1)*10:part*10])
            for q,rr in sorted(rows.items()):
                check([r['trial'] for r in rr]==list(range(1,2001)))
                budgets[q] = budget(rr)
                for rule in byrule:
                    byrule[rule][q] = summarize_question(rr,rule)
            del rows
        budgets['ALL'] = {k:sum(b[k] for b in budgets.values()) for k in budgets[ids[0]]}
        for q,b in budgets.items():
            out['budget'].append(dict(model=model,qid=q,**b))
        evidence = {}
        for rule,groups in byrule.items():
            for q in ids+['ALL']:
                use = list(groups.values()) if q=='ALL' else [groups[q]]
                key = dict(model=model,rule=rule,qid=q)
                means = {}
                for k in [*METHODS,*PAIRS]:
                    stats = histogram_stats(merge(v[0][k] for v in use))
                    variance = Q()
                    for v in use:
                        s = histogram_stats(v[0][k])
                        variance += (s['squares']-s['total']**2/2000)/1999
                    mcse = 100*sqrt(variance/(len(use)**2*2000))
                    means[k] = stats['mean']
                    out['summary' if q=='ALL' else 'diagnostics'].append(
                        dict(**key,metric=k,**stats,mcse_pp=mcse))
                for idx,name in use[0][1]:
                    batch = [v[1][idx,name] for v in use]
                    out['ties'].append(dict(**key,L_tie=idx,metric=name,
                        **histogram_stats(merge(x[0] for x in batch)),
                        flips=sum(x[1] for x in batch),set_changes=sum(x[2] for x in batch)))
                if q=='ALL':
                    for block,k in use[0][2]:
                        stats = histogram_stats(merge(v[2][block,k] for v in use))
                        out['blocks'].append(dict(**key,block=block,metric=k,**stats))
                        if k=='L-I':
                            means['block'+str(block)] = stats['mean']
                for idx,match in [(3,'paired'),(4,'cross')]:
                    by = joint(merge_joint(v[idx] for v in use),match)
                    for c,stat in by.items():
                        out['coverage'].append(dict(**key,alignment=match,cell=c,**stat))
                    check(sum(stat['contribution'] for stat in by.values())==means['L-I'])
                    means[match+'11'] = by['11']['contribution']
                b = budgets[q]
                cover = Q(b['coverage_delta'],b['n'])
                loss = Q(b['I_O'],b['n'])-means['I']-Q(b['L_O'],b['n'])+means['L']
                check(cover+loss==means['L-I'])
                out['loss'].append(dict(**key,coverage_delta=cover,missed_loss_delta=loss,net=cover+loss))
                evidence[rule,q] = means
        tests = {}
        for rule in byrule:
            allq = evidence[rule,'ALL']
            for k in PAIRS+['paired11','cross11']:
                vals = [allq[k]]
                for q in ids:
                    value = (30*allq[k]-evidence[rule,q][k])/29
                    vals.append(value)
                    out['leave_one_out'].append(dict(model=model,rule=rule,excluded=q,metric=k,
                        mean=value,pp=float(100*value),direction=direction(value),
                        changed=int(direction(value)!=direction(allq[k]))))
                tests[rule,k] = vals
        u,f = evidence['U','ALL'],evidence['F','ALL']
        flags = tests['U','L-I']+[u['block'+str(j)] for j in range(1,5)]+[f['L-I'],u['L-M']]
        stable = 1 if min(flags)>0 else -1 if max(flags)<0 else 0
        mechanism = int(stable==1 and min(tests['U','paired11']+tests['U','cross11'])>0)
        bigger = int(min(tests['U','D']+[f['D']])>0)
        out['decision'].append(dict(model=model,stable=stable,robust11=mechanism,D_positive=bigger,
            positive=sum(v>0 for v in flags),zero=flags.count(0),negative=sum(v<0 for v in flags),
            label={1:'续写合票在该条件下稳定占优',-1:'独立初答在该条件下稳定占优',0:'方向或稳健性不足'}[stable]))
    return out


if __name__=='__main__':
    for name,rows in build().items():
        check(encode(rows)==(ROOT/(name+'.csv')).read_bytes().replace(b'\r\n',b'\n'))
        print(name,len(rows),'OK')
