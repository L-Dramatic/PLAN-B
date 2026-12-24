"""Offline public-only reconstruction of all derived CSVs."""
from public_rows import REG,DIMS,KINDS,PAIRS,D,load,question,expect,sign
from collections import Counter,defaultdict
from fractions import Fraction as Q
from math import sqrt
from pathlib import Path
import csv,io

ROOT = Path('reports/007')


def encode(rows):
    buf = io.StringIO()
    out = csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    out.writeheader()
    out.writerows(rows)
    return buf.getvalue().encode('utf8')


def moments(h):
    pos = sum((x*n for x,n in h.items() if x>0),Q())
    neg = sum((x*n for x,n in h.items() if x<0),Q())
    return [sum(h.values()),sum(n for k,n in h.items() if k>0),sum(n for k,n in h.items() if k<0),
            pos,neg,pos+neg,sum((x*x*n for x,n in h.items()),Q())]


def summary(parts):
    stats = [moments(h) for h in parts]
    n,up,down,a,b,z,sq = map(sum,zip(*stats))
    mean = Q(z,n) if n else 'NA'
    se = 'NA'
    if stats and n and len(set(s[0] for s in stats))==1 and stats[0][0]>1:
        t = stats[0][0]
        var = sum((s[6]-s[5]**2/t)/(t-1) for s in stats)
        se = 100*sqrt(var/(len(parts)**2*t))
    return dict(n=n,up=up,down=down,positive=a,negative=b,total=z,squares=sq,mean=mean,
                pp=float(mean*100) if n else 'NA',direction=sign(mean) if n else 'NA',mcse_pp=se)


def add(rows):
    out = Counter()
    for r in rows:
        out.update(r)
    return dict(out)


def describe(out,model,batches,qs,exclude):
    dataset = 'BRUMO'
    ids = sorted(batches)
    checks = defaultdict(dict)
    keep = [q for q in ids if q not in exclude]
    for q in ids+['ALL']:
        subset = [batches[q]] if q!='ALL' else list(batches.values())
        for reg,rule,k in subset[0][0]:
            stats = summary([b[0][reg,rule,k] for b in subset])
            loc = 'summary' if q=='ALL' else 'diagnostics'
            out[loc].append(dict(dataset=dataset,model=model,qid=q,regime=reg,rule=rule,metric=k,**stats))
            if k in PAIRS:
                checks[reg,k][rule+'_'+q] = stats['mean']
            if q in exclude and k in PAIRS:
                out['removed'].append(dict(model=model,regime=reg,qid=q,rule=rule,metric=k,
                        question=stats['mean'],contribution_pp=stats['pp']/30))
        if q=='ALL':
            for reg,key,tag,metric,rule in subset[0][2]:
                parts = [v[2][reg,key,tag,metric,rule] for v in subset]
                s = summary(parts)
                s.pop('mcse_pp')
                out['strata'].append(dict(model=model,regime=reg,split=key,cell=tag,metric=metric,rule=rule,
                    questions=sum(bool(x) for x in parts),**s,share=Q(s['n'],60000),
                    contribution_pp=float(100*s['total']/60000)))
        for reg,key,tag,e in subset[0][6]:
            if key!='all' and q!='ALL':
                continue
            group = [x[6][reg,key,tag,e] for x in subset]
            c = add([x[0] for x in group])
            s = summary([x[1] for x in group])
            s.pop('mcse_pp')
            expect(c.pop('n')==s['n']==sum(c[k] for k in KINDS))
            out['changes'].append(dict(model=model,qid=q,regime=reg,split=key,cell=tag,edge=e,
                questions=sum(bool(x[1]) for x in group),**c,**s,
                set_rate=Q(c['sets'],s['n']) if s['n'] else 'NA',
                flip_rate=Q(c['flips'],s['n']) if s['n'] else 'NA',
                contribution_pp=float(100*s['total']/(2000*len(subset)))))
        for reg in REG:
            info = add([v[3][reg] for v in subset])
            info['max_n'] = max(v[3][reg]['max_n'] for v in subset)
            out['budget'].append(dict(model=model,qid=q,regime=reg,**info))
    for reg in REG:
        for name,subset in [(q,[q]) for q in ids]+[('ALL',ids),('rest27',keep)]:
            lim = add([batches[q][4][reg] for q in subset])
            out['bounds'].append(dict(model=model,qid=name,regime=reg,**lim,
                **{k+'_pp':float(100*lim[k]/lim['n']) for k in ['low','high','actual','common_CL']}))
        for kind in KINDS:
            times = [(q,batches[q][5][reg,kind][1]) for q in ids if batches[q][5][reg,kind][0]]
            q,t = min(times) if times else ('NA','NA')
            out['examples'].append(dict(model=model,regime=reg,kind=kind,qid=q,trial=t,
                n=sum(v[5][reg,kind][0] for v in batches.values())))
    for reg,rule,k,b in batches[ids[0]][1]:
        stats = summary([v[1][reg,rule,k,b] for v in batches.values()])
        out['blocks'].append(dict(dataset=dataset,model=model,regime=reg,rule=rule,block=b,metric=k,**stats))
        if rule=='U' and k in PAIRS:
            checks[reg,k]['block'+str(b)] = stats['mean']
    for reg in REG:
        for rule in 'UF':
            for k in PAIRS:
                for label,group in [('Qstar',qs),('rest27',keep)]:
                    s = summary([batches[q][0][reg,rule,k] for q in group])
                    out['sensitivity'].append(dict(dataset=dataset,model=model,qid=label,regime=reg,
                                                   rule=rule,metric=k,**s))
                    checks[reg,k][rule+('_star' if label=='Qstar' else '_rest')] = s['mean']
                for q in ids:
                    s = summary([batches[u][0][reg,rule,k] for u in ids if u!=q])
                    expect(29*s['mean']==30*checks[reg,k][rule+'_ALL']-checks[reg,k][rule+'_'+q])
                    out['leave_one_out'].append(dict(dataset=dataset,model=model,regime=reg,rule=rule,
                                                       metric=k,excluded=q,**s))
                    if rule=='U':
                        checks[reg,k]['drop_'+q] = s['mean']
    for k in PAIRS:
        pair = []
        for reg in REG:
            d = checks[reg,k]
            drops = ['drop_'+q for q in ids]
            keys = ['U_ALL']+drops+['block'+str(h) for h in range(1,5)]+['F_ALL']
            direction = sign(d['U_ALL'])
            failure = next((x for x in keys if not direction or sign(d[x])!=direction),'none')
            stable = direction if failure=='none' else 0
            low,high = min(keys,key=d.get),max(keys,key=d.get)
            lo,hi = min(drops,key=d.get),max(drops,key=d.get)
            pair.append(dict(dataset=dataset,model=model,regime=reg,metric=k,direction=stable,first_break=failure,
                positive=sum(d[x]>0 for x in keys),negative=sum(d[x]<0 for x in keys),
                zero=sum(d[x]==0 for x in keys),zeros='|'.join(x for x in keys if d[x]==0) or 'none',min_key=low,max_key=high,min_pp=float(d[low]*100),
                max_pp=float(d[high]*100),drop_min_key=lo[5:],drop_max_key=hi[5:],
                drop_min_pp=float(d[lo]*100),drop_max_pp=float(d[hi]*100),Qstar=len(qs),
                label={1:'稳定为正',-1:'稳定为负',0:'方向不稳或为零'}[stable]))
        directions = [r['direction'] for r in pair]
        target = directions[0]
        why = []
        if not target or directions[1]!=target:
            why.append('WR_NR_not_stable_same_direction')
        if not qs:
            why.append('empty_Qstar')
        else:
            for reg in REG:
                for rule in 'UF':
                    if target and sign(checks[reg,k][rule+'_star'])!=target:
                        why.append(reg+'_'+rule+'_Qstar')
        for rec in pair:
            rec.update(sensitivity=target if not why else 0,reason='|'.join(why) or 'pass')
            rec['rest_positive'] = int(all(checks[r,k][u+'_rest']>0 for r in REG for u in 'UF'))
            out['decision'].append(rec)


def build(root=ROOT):
    out = defaultdict(list)
    with (D/'pool.csv').open(encoding='utf8') as f:
        pools = list(csv.DictReader(f))
    expect(len(pools)==60 and len(list((root/'repeat').glob('*.csv')))==96)
    for model in ('M14','G20'):
        ids = sorted(r['qid'] for r in pools if r['model']==model)
        exclude = [q for q in ids if q.startswith(('cd1858','1bd0c2','308569'))]
        qs = sorted(r['qid'] for r in pools if r['model']==model and int(r['A'])>250000)
        expect(len(set(ids))==30 and len(exclude)==3 and len(qs)==(26 if model=='M14' else 25))
        questions = {}
        for i in range(3):
            group = load(root,model,i+1,ids[10*i:10*i+10])
            for q in sorted(group):
                questions[q] = question(group.pop(q))
        describe(out,model,questions,qs,exclude)
        print('public',model,'120000 rows',flush=True)
    for key in DIMS:
        totals = defaultdict(Q)
        for r in out['strata']:
            if r['split']==key:
                totals[r['model'],r['regime'],r['rule'],r['metric']] += r['total']
        for r in out['summary']:
            if r['metric'] in PAIRS:
                expect(totals[r['model'],r['regime'],r['rule'],r['metric']]==r['total'])
    for tab in ['summary','diagnostics','blocks','leave_one_out','sensitivity','strata']:
        groups = defaultdict(dict)
        for rec in out[tab]:
            key = tuple(rec.get(k) for k in 'model regime rule qid block excluded split cell'.split())
            groups[key][rec['metric']] = rec['total']
        for g in groups.values():
            expect(g['C-L']==g['C-Z']+g['Z-E']+g['E-L'])
    return out


if __name__=='__main__':
    for name,rows in build().items():
        expect(encode(rows)==(ROOT/(name+'.csv')).read_bytes().replace(b'\r\n',b'\n'))
        print(name,len(rows),'OK')
