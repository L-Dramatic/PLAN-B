"""Release only anonymous integer counts, scores and diagnostics, after candidate verification."""
from collections import Counter
from fractions import Fraction as Q
import json,gzip,re
from store import P,B,R,guard,read,check,sha,seal,save,now,MODELS
from rebuild import build,encode
from public_rows import KINDS,REG


def export(root,ref):
    folder = root/'repeat'
    folder.mkdir(parents=True)
    manifest = []
    for m in MODELS:
        for j in range(6):
            batches = {(r,b):[] for r in REG for b in range(1,5)}
            for q in sorted(ref['stats'][m])[j*5:j*5+5]:
                check(re.fullmatch('[0-9a-f]{16}',q),'qid')
                name = f'{m}-{q}.gz'
                with gzip.open(P/name,'rb') as records,gzip.open(B/('new1'+name),'rb') as old:
                    for t,(a,b) in enumerate(zip(records,old,strict=True),1):
                        trial = json.loads(a)
                        history = json.loads(b)
                        block = (t-1)//500+1
                        for reg in REG:
                            z = trial[reg]
                            hist = Counter(zip(z['p'],z['r'],z['d'],strict=True))
                            text = '|'.join(f'{x}:{y}:{d}:{count}' for (x,y,d),count in sorted(hist.items()))
                            row = z['row']
                            check(all(type(v)==int or v in KINDS or re.fullmatch('[0-9]+(/[0-9]+)?',v) for v in row.values()),'row')
                            for lane in 'IG':
                                for key in ('n','unique','parent','child','cost','remain','stop','exact_exhausted'):
                                    k = lane+'_'+key
                                    row[k] = history[reg]['row'][k]
                                    check(type(row[k])==int or row[k] in ('budget','exhausted'),'cost data')
                            batches[reg,block].append(dict(dataset='BRUMO',model=m,regime=reg,qid=q,
                                                           trial=t,block=block,**row,hist=text))
            for (reg,block),rows in batches.items():
                check(len(rows)==2500,'shard count')
                path = folder/f'{m}-{reg}-b{block}-p{j//2+1}-{"ab"[j%2]}.csv'
                with path.open('xb') as f:
                    f.write(encode(rows))
                check(path.stat().st_size<=2097152,'shard size')
                manifest.append(dict(file=path.relative_to(root).as_posix(),rows=len(rows),
                                     sha256=sha(path),bytes=path.stat().st_size))
    return manifest


def compare(tables,ref,cfg):
    for tab in ('diagnostics','blocks','summary','leave_one_out','sensitivity'):
        for x in tables[tab]:
            stats = ref['stats'][x['model']]
            key = '/'.join(x[k] for k in ['regime','rule','metric'])
            group = list(stats)
            if tab=='diagnostics':
                group = [x['qid']]
            elif tab=='leave_one_out':
                group.remove(x['excluded'])
            elif tab=='sensitivity':
                group = [q for q in group if q not in cfg['history']['drop']] if x['qid']=='rest27' else cfg['star'][x['model']]
            cols = [stats[q]['totals'][key] for q in group]
            if tab=='blocks':
                check(sum(Q(v[4+x['block']]) for v in cols)==x['total'],'block',x)
            else:
                for i,k in enumerate(['total','positive','squares','up','down']):
                    check(sum(Q(v[i]) for v in cols)==x[k],'moment',x)
            check(abs(float(100*x['total']/x['n'])-x['pp'])<=1e-10,'display',x)
    for x in tables['decision']:
        a = ref['decisions'][x['model']][x['metric']]
        check([x['direction'],x['sensitivity'],x['rest_positive']]==[a[REG.index(x['regime'])],a[2],a[3]],'decision',x)
    for x in tables['strata']:
        key = f"{x['regime']}/{x['split']}/{x['cell']}"
        check(sum(s['cells'].get(key,0) for s in ref['stats'][x['model']].values())==x['n'],'stratum')
    for x in tables['changes']:
        if x['qid']=='ALL':
            continue
        cells = ref['stats'][x['model']][x['qid']]['cells']
        for k in KINDS:
            check(cells.get(f"{x['regime']}/{x['edge']}_kind/{k}",0)==x[k],'change class',x,k)
    for x in tables['bounds']:
        key = x['model']+x['regime']
        if x['qid']=='ALL':
            a = cfg['anchors'][key]
            check([x['unresolved'],x['common'],x['gain'],x['loss']]==a[:4],'prior counts',x)
            check(all(abs(x[k]-v)<=1e-6 for k,v in zip(('low_pp','high_pp','common_CL_pp'),a[4:7])),'prior bounds',x)
        if x['qid']=='rest27' and x['model']=='M14':
            a = cfg['rest'][key]
            check([x['gain'],x['loss']]==a[:2] and abs(x['low_pp']-a[2])<=1e-6 and abs(x['high_pp']-a[3])<=1e-6,'rest prior',x)
    for x in tables['budget']:
        if x['qid']=='ALL':
            check(x['max_n']==cfg['anchors'][x['model']+x['regime']][7],'max group',x)


def main():
    cfg = guard('tests','main','second')
    ref = read(P/'second.json')
    root = P/'public'
    manifest = export(root,ref)
    tables = build(root)
    compare(tables,ref,cfg)
    for k,rows in tables.items():
        with (root/(k+'.csv')).open('xb') as f:
            f.write(encode(rows))
    paths = sorted(root.rglob('*.csv'))
    save(P/'manifest.json',dict(time=now(),shards=manifest,rows={k:len(v) for k,v in tables.items()},
         sha256={p.relative_to(root).as_posix():sha(p) for p in paths}))
    seal('release',paths+[P/'manifest.json',P/'second.lock.json'])
    (R/'repeat').mkdir()
    for p in paths:
        with (R/p.relative_to(root)).open('xb') as f:
            f.write(p.read_bytes())
    print('public comparison passed',now())


if __name__=='__main__':
    main()
