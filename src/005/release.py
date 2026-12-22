"""Create only predeclared data types and check the public rebuild before publication."""
import gzip,json,re
from fractions import Fraction as Q
from store import guard,P,R,read,save,check,MODELS,now,seal,sha
from rebuild import build,encode


def release():
    cfg = guard('pool','main','second')
    pools = read(P/'pool.json')
    reference = read(P/'second.json')
    root = P/'public'
    (root/'repeat').mkdir(parents=True)
    manifest = []
    def write(name,rows):
        file = root/name
        with file.open('xb') as f:
            f.write(encode(rows))
        check(file.stat().st_size<=2097152,'shard size',name)
        manifest.append(dict(file=name,rows=len(rows),bytes=file.stat().st_size,sha256=sha(file)))
    write('pool.csv',[dict(model=m,qid=q,**pools[m][q]) for m in MODELS for q in sorted(pools[m])])
    for m in MODELS:
        for j in range(3):
            batches = {(r,b):[] for r in ('WR','NR') for b in range(1,5)}
            for q in sorted(pools[m])[j*10:j*10+10]:
                check(re.fullmatch('[0-9a-f]{16}',q),'qid')
                with gzip.open(P/f'{m}-{q}.gz','rt',encoding='utf8') as f:
                    for t,line in enumerate(f,1):
                        item = json.loads(line)
                        b = 1+(t-1)//500
                        for r in ('WR','NR'):
                            d = item[r]['row']
                            check(all(type(x)==int or x in ['NA','exhausted','budget'] or
                                      re.fullmatch('[0-9]+(/[0-9]+)?',x) for x in d.values()),'numeric')
                            batches[r,b].append(dict(model=m,regime=r,qid=q,trial=t,block=b,**d))
            for (r,b),rows in batches.items():
                check(len(rows)==5000,'coverage')
                write(f'repeat/{m}-{r}-b{b}-p{j+1}.csv',rows)
    tables = build(root)
    for x in tables['diagnostics']+tables['sensitivity']:
        if x['qid'] in ['ALL','Qstar']:
            continue
        v = reference['stats'][x['model']][x['qid']]['totals']['/'.join([x['regime'],x['rule'],x['metric']])]
        check([x[k] for k in ('total','positive','squares','up','down')]==list(map(Q,v[:5])),'public stats',x)
    for x in tables['transitions']+tables['margins']:
        if x['qid']=='ALL' or x['split']=='ties':
            continue
        cells = reference['stats'][x['model']][x['qid']]['cells']
        check(cells.get('/'.join([x['regime'],x['split'],x['cell']]),0)==x['n'],'public strata',x)
    for x in tables['blocks']+tables['summary']+tables['leave_one_out']:
        key = '/'.join([x['regime'],x['rule'],x['metric']])
        expected = sum(Q(rec['totals'][key][4+x['block'] if 'block' in x else 0]) for q,rec in
                       reference['stats'][x['model']].items() if q!=x.get('excluded'))
        check(x['total']==expected and abs(x['pp']-float(expected*100/x['n']))<=1e-10,'public means',x)
    for x in tables['bounds']:
        if x['regime']=='WR' and x['qid']=='ALL':
            low,high,u,v = cfg['bounds'][x['model']]
            check(abs(x['low_pct']-low)<=1e-8 and abs(x['high_pct']-high)<=1e-8 and
                  x['above']==u and x['below']==v and not x['violations'],'WR anchors',x)
    for x in tables['decision']:
        v = reference['decision'][x['model']][x['metric']]
        check(x['direction']==v[int(x['regime']=='NR')] and x['sensitivity']==v[2],'public judgment',x)
    for name,rows in tables.items():
        with (root/(name+'.csv')).open('xb') as f:
            f.write(encode(rows))
    paths = sorted(root.rglob('*.csv'))
    save(P/'manifest.json',dict(checked=now(),shards=manifest,rows={k:len(v) for k,v in tables.items()},
                                sha256={f.relative_to(root).as_posix():sha(f) for f in paths}))
    seal('release',paths+[P/'manifest.json',P/'second.lock.json'])
    (R/'repeat').mkdir()
    for file in paths:
        with (R/file.relative_to(root)).open('xb') as out:
            out.write(file.read_bytes())
    print('public checks passed',now())


if __name__=='__main__':
    release()
