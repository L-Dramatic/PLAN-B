"""File formats, provenance and stop-on-conflict guards."""
import hashlib,json,stat,csv,io
from pathlib import Path
from datetime import datetime,timezone,timedelta

P = Path('.private/010')
R = Path('reports/010')
BASE = '488df881ccdf04180d7ec04fc8af41cd20612f6a'
OLD = Path('.private/009')
PUB = Path('reports/009')
MODES = ('S0','B','P','G','Q')


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def save(p,x,pretty=False):
    with p.open('x',encoding='utf8',newline='\n') as f:
        json.dump(x,f,ensure_ascii=False,default=str,allow_nan=False,indent=1 if pretty else None)
        f.write('\n')


def check(ok,reason,*context):
    if not ok:
        if P.exists() and not (P/'failure.json').exists():
            save(P/'failure.json',[now(),reason,context])
        raise ValueError(reason)


def seal(stage,paths):
    lock = P/(stage+'.lock.json')
    save(lock,dict(time=now(),protocol=sha(R/'protocol.json'),
                   files={p.relative_to(P).as_posix():sha(p) for p in paths}),True)
    for f in paths+[lock]:
        f.chmod(stat.S_IREAD)


def guard(*stages):
    cfg = read(R/'protocol.json')
    check(sha(R/'protocol.json')==sha(P/'snapshot/protocol.json'),'protocol')
    for k,v in cfg['frozen'].items():
        check(sha(Path(k))==v==sha(P/'snapshot'/Path(k).name),'snapshot',k)
    check(history()==cfg['history'],'history')
    for s in stages:
        a = read(P/(s+'.lock.json'))
        check(a['protocol']==sha(R/'protocol.json'),'lock protocol',s)
        for k,v in a['files'].items():
            check(sha(P/k)==v,'lock',s,k)
    if stages:
        check('tests' in stages and read(P/'tests.json')['passed'],'test gate')
    return cfg


def encoded(rows):
    f = io.StringIO(newline='')
    w = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


def write(p,rows):
    b = encoded(rows)
    check(len(b)<=2097152,'size',p)
    with p.open('xb') as f:
        f.write(b)


def records(p):
    with p.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def key(r):
    return {k:r[k] for k in ('qid','fold','seed','side')}



def history():
    import re,subprocess
    hashes = re.findall(r'`([a-f0-9]{64})`',(R/'TASK.md').read_text(encoding='utf8'))
    check(len(hashes)==6,'anchor count')
    anchors = dict(zip(['TASK.md','protocol.json','inputs.json','checks.json'],hashes[:4]))
    for name,h in anchors.items():
        path = PUB/name
        obj = subprocess.check_output(['git','show',BASE+':'+path.as_posix()])
        check(sha(path)==h==hashlib.sha256(obj).hexdigest(),'Git',name)
    info = read(PUB/'inputs.json')
    audit = read(PUB/'checks.json')
    check(audit['passed'] and info['protocol']==anchors['protocol.json'],'old status')
    locks = {}
    for s in ('tests','input','states','training','actions','result'):
        name = s+'.lock.json'
        path = OLD/name
        lock = read(path)
        check(sha(path)==info['locks'][name]['sha256'] and lock['protocol']==info['protocol'],'lock',name)
        for k,v in lock['files'].items():
            check(sha(OLD/k)==v,'bound item',k)
        locks[name] = sha(path)
    shards = {}
    for r in info['shards']:
        name = r['file']
        if name.startswith(('pilot/','repeat/')):
            p = PUB/name
            check(sha(p)==r['sha256']==audit['sha256'][name] and p.stat().st_size==r['bytes']
                  and r['rows']==2000 and p.read_bytes().count(b'\n')==2001,'shard',name)
            shards[name] = r['sha256']
    check(set(shards)=={f'{folder}/f{f}-b{b}.csv' for folder in ['pilot','repeat'] for f in range(5)
                        for b in range(4)},'partitions')
    check(sha(OLD/'processed.json')==hashes[4]==info['data_sha256'] and
          sha(OLD/'permutations.bin')==hashes[5]==info['permutation']['sha256'],'source binding')
    return dict(anchors=anchors,locks=locks,shards=shards,source=hashes[4],permutations=hashes[5])


def chunks():
    for f in range(5):
        for b in range(4):
            yield f,b,f'f{f}-b{b}'


def inputs():
    items = read(OLD/'features.json')
    ids = read(OLD/'map.json')
    order = (OLD/'permutations.bin').read_bytes()
    check([x['qid'] for x in items]==ids and len(set(ids))==len(ids)==200 and len(order)==2560000,'map')
    return items,order


def paths(items,order,f,b):
    selected = sorted((x['qid'],j) for j,x in enumerate(items) if x['fold']==f)
    check(len(selected)==40,'fold')
    for seed in range(b*25,b*25+25):
        for side in 'AB':
            for q,j in selected:
                pos = (seed*200+j)*128+32*(side=='B')
                seq = order[pos:pos+32]
                yield dict(qid=q,fold=f,seed=seed,side=side),items[j],seq


def source(item,slots):
    def draw(i):
        j = slots[i]
        return item['answers'][j],item['fees'][j]
    return draw
