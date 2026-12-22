"""Stage anonymous tables, rederive metrics using public data, compare to sealed runs."""
import gzip,json,re
from fractions import Fraction as Q
from pathlib import Path
from storage import P,R,B,MODELS,read,save,sha,guard,seal,require,now
from rebuild import build,encode


def release():
    guard('admission','main','second')
    root = P/'release'
    (root/'repeat').mkdir(parents=True)
    lookup = dict(read(B/'mapping.json'))
    ids = sorted(lookup)
    require(all(re.fullmatch('[0-9a-f]{16}',q) for q in ids),'anonymous qid')
    inp = read(P/'admission.json')
    manifest = []
    def write(file,rows):
        require(all(v=='NA' or type(v) in (int,float) for r in rows for k,v in r.items()
                    if k not in ('model','qid')),'numeric fields')
        blob = encode(rows)
        require(len(blob)<=2097152,'size')
        path = root/file
        with path.open('xb') as f:
            f.write(blob)
        manifest.append(dict(file=file,rows=len(rows),bytes=len(blob),sha256=sha(path)))
    write('pool.csv',[dict(model=m,qid=q,**inp[m][str(lookup[q])][3]) for m in MODELS for q in ids])
    for model in MODELS:
        for part in range(3):
            batches = [[] for _ in range(4)]
            for q in ids[part*10:part*10+10]:
                with gzip.open(P/(model+'-'+q+'.gz'),'rt',encoding='utf8') as f:
                    for t,line in enumerate(f,1):
                        b = (t-1)//500
                        batches[b].append(dict(model=model,qid=q,trial=t,block=b+1,**json.loads(line)['row']))
            for b,batch in enumerate(batches,1):
                require(len(batch)==5000,'partition')
                write(f'repeat/{model}-b{b}-p{part+1}.csv',batch)
    tables = build(root)
    record = read(P/'primary.json')
    primary = record['stats']
    independent = read(P/'second.json')
    triggers = 0
    for r in tables['diagnostics']:
        expected = primary[r['model']][r['qid']][r['rule']]['metrics'][r['metric']]
        require([r['total'],r['positive'],r['squares']]==list(map(Q,expected)),'public metrics',r)
    for r in tables['coverage']:
        if r['qid']=='ALL':
            continue
        src = primary[r['model']][r['qid']][r['rule']]
        i = ['11','01','10','00'].index(r['cell'])
        if r['alignment']=='paired':
            require(r['total']==Q(src['paired'][i]),'paired cell',r)
        else:
            require(r['proportion']==Q(src['cross'][3+i]) and
                    r['contribution']==(Q(src['cross'][i]) if i<3 else 0),'cross cell',r)
    for r in tables['ties']:
        if r['qid']!='ALL' and r['metric']=='C-L':
            require(Q(primary[r['model']][r['qid']][r['rule']]['ties'][r['L_tie']])==r['total'],'ties')
    for r in tables['blocks']:
        if r['metric']=='L-I':
            require(r['total']==sum(Q(q[r['rule']]['blocks'][r['block']-1])
                                    for q in primary[r['model']].values()),'blocks')
    for r in tables['leave_one_out']:
        k = r['metric']
        vals = []
        for q,v in independent['stats'][r['model']].items():
            if q!=r['excluded']:
                s = v[r['rule']]
                vals.append(Q(s['cross'][0]) if k=='cross11' else
                            Q(s['paired'][0])/2000 if k=='paired11' else Q(s['metrics'][k][0])/2000)
        require(len(vals)==29 and r['mean']==sum(vals)/29,'deletion',r)
    for r in tables['decision']:
        v = [r['stable'],r['robust11'],r['D_positive']]
        require(v==record['verdict'][r['model']]==independent['verdict'][r['model']],'decision')
    for name,rows in tables.items():
        with (root/(name+'.csv')).open('xb') as f:
            f.write(encode(rows))
    paths = list(root.rglob('*.csv'))
    save(P/'manifest.json',dict(time=now(),shards=manifest,rows={k:len(v) for k,v in tables.items()},
                               sha256={f.relative_to(root).as_posix():sha(f) for f in paths}))
    seal('release',paths+[P/'manifest.json',P/'second.lock.json'])
    (R/'repeat').mkdir()
    for file in paths:
        with (R/file.relative_to(root)).open('xb') as out:
            out.write(file.read_bytes())
    print(tables['decision'])


if __name__=='__main__':
    release()
