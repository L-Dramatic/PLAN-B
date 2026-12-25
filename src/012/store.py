"""File formats, provenance and stop-on-conflict guards."""
import hashlib,json,stat,csv,io
from pathlib import Path
from datetime import datetime,timezone,timedelta

P = Path('.private/012')
R = Path('reports/012')
BASE = '094a87d735a4912fc5e947c87b0685bf1807e408'
OLD = Path('.private/011')
PUB = Path('reports/011')
MODES = ('S0','G','F','R','Q')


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
    if stage!='tests':
        paths = paths+[P/(STAGES[STAGES.index(stage)-1]+'.lock.json')]
    save(lock,dict(time=now(),protocol=sha(R/'protocol.json'),
                   files={p.relative_to(P).as_posix():sha(p) for p in paths}),True)
    for f in paths+[lock]:
        f.chmod(stat.S_IREAD)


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



STAGES = 'tests paired schedule verify aggregate release'.split()
CELLS = ['H4','A4','H1','A1']
def history():
    import re, subprocess
    hashes = re.findall(r'`([a-f0-9]{64})`',(R/'TASK.md').read_text(encoding='utf8'))
    assert len(hashes)==5
    anchors = dict(zip(['TASK.md','protocol.json','inputs.json','checks.json'],hashes[:4]))
    for name,d in anchors.items():
        path = PUB/name
        assert sha(path)==d==hashlib.sha256(subprocess.check_output(['git','show',BASE+':'+path.as_posix()])).hexdigest()
    x = read(PUB/'inputs.json')
    y = read(PUB/'checks.json')
    assert y['passed'] and x['protocol']==anchors['protocol.json']==sha(OLD/'snapshot/protocol.json')
    for f,h in read(PUB/'protocol.json')['frozen'].items():
        assert sha(Path(f))==sha(OLD/'snapshot'/Path(f).name)==h
    for f,h in y['sha256'].items():
        assert sha(PUB/f)==h
    locks = {}
    for k,v in x['locks'].items():
        lock = read(OLD/k)
        assert sha(OLD/k)==v['sha256'] and (k=='tests.lock.json' or lock['protocol']==x['protocol'])
        for f,h in lock['files'].items():
            assert sha(OLD/f)==h
        locks[k] = sha(OLD/k)
    src = read(PUB/'protocol.json')
    assert len(src['frozen'])==15 and len(y['sha256'])==28 and len(x['shards'])==16 and len(locks)==7
    for row in x['shards']:
        assert row['sha256']==y['sha256'][row['file']] and (PUB/row['file']).stat().st_size==row['bytes']
    for c in CELLS:
        assert sha(OLD/(c+'.bin'))==hashes[4]==x['paired']['cells'][c]['permutation_sha256']
        assert sha(OLD/(c+'.raw'))==x['download']['files'][c]['sha256']
    receipt = read(OLD/'remote.json')
    assert receipt['experiment']=='af0eb34f303ac3142a22dc14febb0cc10cbdd18f' and len(receipt['verified'])==49
    return dict(anchors=anchors,locks=locks,manifest=len(y['sha256']),permutation=hashes[4],
                frozen=len(src['frozen']),shards=len(x['shards']),prior=receipt['experiment'])


def guard(last):
    assert __debug__
    proto = R/'protocol.json'
    cfg = read(proto)
    assert sha(proto)==sha(P/'snapshot/protocol.json')
    for f,h in cfg['frozen'].items():
        assert sha(Path(f))==h==sha(P/'snapshot'/Path(f).name)
    assert cfg['history']==history() and read(P/'tests.json')['passed']
    for stage in STAGES[:STAGES.index(last)+1]:
        x = read(P/(stage+'.lock.json'))
        if stage!='tests':
            assert x['protocol']==sha(proto)
        for f,h in x['files'].items():
            assert sha(P/f)==h
    return cfg


def blocks(c):
    for b in range(4):
        yield b,f'{c}-b{b}'
