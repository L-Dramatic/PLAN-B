"""Create only predeclared data types and check the public rebuild before publication."""
import gzip,json,re
from fractions import Fraction as Q
from store import guard,P,R,read,save,check,MODELS,now,seal,sha
from rebuild import build,encode


def release():
    cfg = guard('tests','pool','old1','old2','new1','new2')
    pools = read(P/'pool.json')
    refs = {'AIME':read(P/'old2.json'),'BRUMO':read(P/'new2.json')}
    root = P/'public'
    (root/'repeat').mkdir(parents=True)
    (root/'archive_check').mkdir()
    manifest = []
    def write(name,rows):
        file = root/name
        with file.open('xb') as f:
            f.write(encode(rows))
        check(file.stat().st_size<=2097152,'shard size',name)
        manifest.append(dict(file=name,rows=len(rows),bytes=file.stat().st_size,sha256=sha(file)))
    write('pool.csv',[dict(dataset='BRUMO',model=m,qid=q,**pools[m][q]) for m in MODELS for q in sorted(pools[m])])
    for dataset,ref in refs.items():
        old = dataset=='AIME'
        directory,stage = ('archive_check','old1') if old else ('repeat','new1')
        for m in MODELS:
            for j in range(3):
                batches = {(r,b):[] for r in ('WR','NR') for b in range(1,5)}
                for q in sorted(ref['stats'][m])[j*10:j*10+10]:
                    check(re.fullmatch('[0-9a-f]{16}',q),'qid')
                    with gzip.open(P/f'{stage}{m}-{q}.gz','rt',encoding='utf8') as f:
                        for t,line in enumerate(f,1):
                            item = json.loads(line)
                            b = 1+(t-1)//500
                            for r in ('WR','NR'):
                                d = item[r]['row']
                                if old:
                                    d = {k:v for k,v in d.items() if k.split('_')[0] not in
                                         'I P R L IP PL IR IL PR RL overlap'.split() or k in ('R_max','P_peak')}
                                check(all(type(x)==int or x in ['NA','exhausted','budget'] or
                                          re.fullmatch('[0-9]+(/[0-9]+)?',x) for x in d.values()),'numeric')
                                batches[r,b].append(dict(dataset=dataset,model=m,regime=r,qid=q,trial=t,block=b,**d))
                for (r,b),rows in batches.items():
                    check(len(rows)==5000,'coverage')
                    write(f'{directory}/{m}-{r}-b{b}-p{j+1}.csv',rows)
    tables = build(root)
    for x in tables['diagnostics']+tables['sensitivity']:
        if x['qid'] in ['ALL','Qstar']:
            continue
        v = refs[x['dataset']]['stats'][x['model']][x['qid']]['totals']['/'.join([x['regime'],x['rule'],x['metric']])]
        check([x[k] for k in ('total','positive','squares','up','down')]==list(map(Q,v[:5])),'public stats',x)
    for x in tables['strata']+tables['intersections']:
        if x['qid']=='ALL' or x['split']=='ties':
            continue
        cells = refs[x['dataset']]['stats'][x['model']][x['qid']]['cells']
        check(cells.get('/'.join([x['regime'],x['split'],str(x['cell'])]),0)==x['n'],'public strata',x)
    for x in tables['blocks']+tables['summary']+tables['leave_one_out']:
        key = '/'.join([x['regime'],x['rule'],x['metric']])
        expected = sum(Q(rec['totals'][key][4+x['block'] if 'block' in x else 0]) for q,rec in
                       refs[x['dataset']]['stats'][x['model']].items() if q!=x.get('excluded'))
        check(x['total']==expected and abs(x['pp']-float(expected*100/x['n']))<=1e-10,'public means',x)
    for x in tables['bounds']:
        if x['dataset']=='AIME' and x['qid']=='ALL':
            anchor = cfg['anchors'][x['model']+x['regime']]
            check([x['ties'],x['distinct_ties'],x['unresolved']]==anchor[:3] and not x['violations'] and
                  all(abs(x[k]-v)<=1e-6 for k,v in zip(['R_low','R_high','L_low','L_high'],anchor[3:7])),
                  'historical interval',x)
    for x in tables['summary']:
        if x['dataset']=='AIME' and x['rule']=='U' and x['metric']=='J-R':
            check(abs(x['pp']-cfg['anchors'][x['model']+x['regime']][-1])<=1e-6,'J-R prior',x)
    for x in tables['decision']:
        v = refs[x['dataset']]['decision'][x['model']][x['metric']]
        check(x['direction']==v[int(x['regime']=='NR')] and x['sensitivity']==v[2],'public judgment',x)
    for name,rows in tables.items():
        with (root/(name+'.csv')).open('xb') as f:
            f.write(encode(rows))
    paths = sorted(root.rglob('*.csv'))
    save(P/'manifest.json',dict(checked=now(),shards=manifest,rows={k:len(v) for k,v in tables.items()},
                                sha256={f.relative_to(root).as_posix():sha(f) for f in paths}))
    seal('release',paths+[P/'manifest.json',P/'new2.lock.json',P/'old2.lock.json'])
    (R/'archive_check').mkdir()
    (R/'repeat').mkdir()
    for file in paths:
        with (R/file.relative_to(root)).open('xb') as out:
            out.write(file.read_bytes())
    print('public checks passed',now())


if __name__=='__main__':
    release()
