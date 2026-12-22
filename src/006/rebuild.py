"""Offline public-only reconstruction of all derived CSVs."""
from public_rows import REG,OLD,NEW,load,question,expect,sign
from collections import Counter,defaultdict
from fractions import Fraction as Q
from math import sqrt
from pathlib import Path
import csv,io

ROOT = Path('reports/006')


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


def describe(out,model,batches,qs,old):
    PAIRS = OLD if old else NEW
    dataset = 'AIME' if old else 'BRUMO'
    ids = sorted(batches)
    checks = defaultdict(dict)
    for q in ids+['ALL']:
        subset = [batches[q]] if q!='ALL' else list(batches.values())
        for reg,rule,k in subset[0][0]:
            stats = summary([b[0][reg,rule,k] for b in subset])
            loc = 'sensitivity' if reg=='delta' else 'summary' if q=='ALL' else 'diagnostics'
            out[loc].append(dict(dataset=dataset,model=model,qid=q,regime=reg,rule=rule,metric=k,**stats))
            if reg!='delta' and k in PAIRS:
                checks[reg,k][rule+'_'+q] = stats['mean']
        for reg,key,tag,metric,rule in subset[0][2]:
            s = summary([b[2][reg,key,tag,metric,rule] for b in subset])
            s.pop('mcse_pp')
            denom = 2000*len(subset)
            out['strata' if key=='layer' else 'intersections'].append(
                dict(dataset=dataset,model=model,qid=q,regime=reg,split=key,cell=tag,metric=metric,rule=rule,
                     **s,denominator=denom,share=Q(s['n'],denom),contribution_pp=float(100*s['total']/denom)))
        for reg,key,tag in subset[0][6]:
            c = add([b[6][reg,key,tag] for b in subset])
            out['candidates'].append(dict(dataset=dataset,model=model,qid=q,regime=reg,split=key,cell=tag,**c))
        for reg in REG:
            info = add([b[3][reg] for b in subset])
            out['budget'].append(dict(dataset=dataset,model=model,qid=q,regime=reg,**info))
            lim = add([b[4][reg] for b in subset])
            for x in 'RL':
                for y in ('low','high','actual'):
                    lim[x+'_'+y] = float(100*(lim[y]-lim[x])/lim['n'])
            out['bounds'].append(dict(dataset=dataset,model=model,qid=q,regime=reg,**lim))
            for val,n in sorted(add([b[7][reg] for b in subset]).items()):
                out['uncertain'].append(dict(dataset=dataset,model=model,qid=q,regime=reg,X_U=val,n=n))
    for reg,rule,k,b in batches[ids[0]][1]:
        stats = summary([v[1][reg,rule,k,b] for v in batches.values()])
        out['blocks'].append(dict(dataset=dataset,model=model,regime=reg,rule=rule,block=b,metric=k,**stats))
        if rule=='U' and k in PAIRS:
            checks[reg,k]['block'+str(b)] = stats['mean']
    for reg in REG:
        for rule in 'UF':
            for k in PAIRS:
                if qs and not old:
                    s = summary([batches[q][0][reg,rule,k] for q in qs])
                    out['sensitivity'].append(dict(dataset=dataset,model=model,qid='Qstar',regime=reg,
                                                   rule=rule,metric=k,**s))
                    checks[reg,k][rule+'_star'] = s['mean']
                for q in ids:
                    s = summary([batches[u][0][reg,rule,k] for u in ids if u!=q])
                    expect(29*s['mean']==30*checks[reg,k][rule+'_ALL']-checks[reg,k][rule+'_'+q])
                    out['leave_one_out'].append(dict(dataset=dataset,model=model,regime=reg,rule=rule,
                                                       metric=k,excluded=q,**s))
                    if rule=='U':
                        checks[reg,k]['drop_'+q] = s['mean']
        for kind in sorted({k for v in batches.values() for r,k in v[5] if r==reg}):
            q,t = min((q,v[5][reg,kind]) for q,v in batches.items() if (reg,kind) in v[5])
            out['examples'].append(dict(dataset=dataset,model=model,regime=reg,kind=kind,qid=q,trial=t,
                                         rank='NA',question_pp='NA',rest_pp='NA'))
        for k in PAIRS:
            d = checks[reg,k]
            for side in (1,-1):
                order = sorted((q for q in ids if sign(d['U_'+q])==side),key=lambda q:(-side*d['U_'+q],q))
                rest = [d['U_'+q] for q in ids if q not in order[:3]]
                for rank,q in enumerate(order[:3],1):
                    out['examples'].append(dict(dataset=dataset,model=model,regime=reg,kind=k+'_top_'+str(side),
                        qid=q,trial='NA',rank=rank,question_pp=float(100*d['U_'+q]),rest_pp=float(100*sum(rest)/len(rest))))
    if old:
        return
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
                zero=sum(d[x]==0 for x in keys),min_key=low,max_key=high,min_pp=float(d[low]*100),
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
            out['decision'].append(rec)


def build(root=ROOT):
    out = defaultdict(list)
    for old in (True,False):
        poolfile = (Path('reports/005') if old else root)/'pool.csv'
        with poolfile.open(encoding='utf8') as f:
            pools = list(csv.DictReader(f))
        expect(len(pools)==60 and len(list((root/('archive_check' if old else 'repeat')).glob('*.csv')))==48)
        for model in ['M14','G20']:
            data = {r['qid']:{k:int(v) for k,v in r.items() if k not in ('model','qid','dataset')}
                    for r in pools if r['model']==model}
            ids = sorted(data)
            expect(len(ids)==30)
            for info in data.values():
                expect(info['A']<info['H'] and info['Qstar']==(info['A']>250000)
                       and info['I_exhaust']==(info['A']<=250000) and info['G_exhaust']==(info['H']<=250000))
            qs = [q for q in ids if data[q]['Qstar']]
            questions = {}
            for i in range(3):
                group = load(root,model,i+1,ids[10*i:10*i+10],data,old)
                for q in sorted(group):
                    questions[q] = question(group.pop(q),old)
            describe(out,model,questions,qs,old)
    for name in ['strata','intersections']:
        sums = defaultdict(Q)
        for r in out[name]:
            sums[tuple(r[k] for k in ('dataset','model','regime','qid','rule','metric'))] += r['total']
        for r in out['diagnostics']+out['summary']:
            if r['metric'] in ('X-R','J-X','L-J','L-R'):
                expect(sums[tuple(r[k] for k in ('dataset','model','regime','qid','rule','metric'))]==r['total'])
    return out


if __name__=='__main__':
    for name,rows in build().items():
        expect(encode(rows)==(ROOT/(name+'.csv')).read_bytes().replace(b'\r\n',b'\n'))
        print(name,len(rows),'OK')
