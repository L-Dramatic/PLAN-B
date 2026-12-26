"""Adapted from PLAN-B 014 and 010. File formats, provenance and stop-on-conflict guards."""
import hashlib,json,stat,csv,io
from pathlib import Path
from datetime import datetime,timezone,timedelta

P = Path('.private/015')
R = Path('reports/015')
BASE = '0c874847d1ad246f68de571489fb8623f2501ef3'
OLD = Path('.private/009')
PUB = Path('reports/009')
KEY = ('qid','fold','seed','side')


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
    budget()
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



STAGES = 'tests input blind score primal dual rebuild release'.split()
START = '2026-12-26T23:44:41+08:00'


def elapsed():
    return (datetime.fromisoformat(now())-datetime.fromisoformat(START)).total_seconds()


def budget():
    import sys
    assert 0<elapsed()<6900
    assert sum(f.stat().st_size for d in (P,R,Path('src/015'),Path('tests/015')) for f in d.rglob('*') if f.is_file())<1536*2**20
    if sys.platform=='win32':
        import ctypes
        data = (ctypes.c_size_t*11)()
        data[0] = ctypes.sizeof(data)
        assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(data),ctypes.sizeof(data))
        assert max(data[1],data[2])<6*2**30




def history():
    import re,subprocess
    task = (R/'TASK.md').read_text(encoding='utf8')
    pairs = re.findall(r'`(reports/[^ `]+)` \| `([0-9a-f]{64})`',task)
    hashes = re.findall(r'`([0-9a-f]{64})`',task)
    assert len(pairs)==7 and len(hashes)==9
    for name,h in pairs:
        obj = subprocess.check_output(['git','show',BASE+':'+name])
        assert sha(Path(name))==h==hashlib.sha256(obj).hexdigest()
    info = read(PUB/'inputs.json')
    audit = read(PUB/'checks.json')
    assert audit['passed'] and info['protocol']==hashes[4]==sha(OLD/'snapshot/protocol.json')
    for name,h in read(PUB/'protocol.json')['frozen'].items():
        assert sha(Path(name))==sha(OLD/'snapshot'/Path(name).name)==h
    locks = {}
    for name,a in info['locks'].items():
        f = OLD/name
        assert sha(f)==a['sha256'] and read(f)['protocol']==hashes[4]
        for k,v in read(f)['files'].items():
            assert sha(OLD/k)==v
        locks[name] = sha(f)
    assert len(locks)==8
    for k,v in audit['sha256'].items():
        assert sha(PUB/k)==v
    shards = {}
    for t in info['shards']:
        name = t['file']
        if name.startswith(('repeat/','pilot/')):
            assert sha(PUB/name)==audit['sha256'][name]==t['sha256'] and t['rows']==2000
            shards[name] = t['sha256']
    assert len(shards)==40
    assert sha(OLD/'processed.json')==hashes[7]==info['data_sha256']
    assert sha(OLD/'permutations.bin')==hashes[8]==info['permutation']['sha256']
    assert read(OLD/'remote.json')['experiment']=='537d4249f20867fe4410b23598e69804e38cb7be'
    return dict(anchors=dict(pairs),locks=locks,shards=shards,source=hashes[7],permutations=hashes[8],
                binding=read(OLD/'input.lock.json')['files'])


def guard(last):
    budget()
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
