"""File formats, provenance and stop-on-conflict guards."""
import hashlib,json,stat,csv,io
from pathlib import Path
from datetime import datetime,timezone,timedelta

P = Path('.private/009')
R = Path('reports/009')
RAW = P/'processed.json'
BASE = '004eb75bf50671b668625396a967382409c9005a'
BLOB = '57deee98f14a032c7ab047f5baf47216243b9011'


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
    check(sha(RAW)==cfg['data_sha256'],'data')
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
