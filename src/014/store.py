"""Adapted from PLAN-B 013. File formats, provenance and stop-on-conflict guards."""
import hashlib,json,stat,csv,io
from pathlib import Path
from datetime import datetime,timezone,timedelta

P = Path('.private/014')
R = Path('reports/014')
BASE = '04d3a29df8742566a8d5c9c6e6542c9ceedfb7d4'
OLD = Path('.private/011')
PUB = Path('reports/011')
KEY = ('cell','qid','seed','side')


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



STAGES = 'tests paired schedule verify aggregate release'.split()
CELLS = ['H4','A4','H1','A1']
LAST = Path('reports/012')
PREV = Path('.private/012')
REF = Path('reports/013')
LOG = Path('.private/013')


RESUME = '2026-12-26T16:59:39+08:00'
PRIOR_SECONDS = 396  # conservatively include previous receipt and closeout after the guard


def elapsed():
    return PRIOR_SECONDS+(datetime.fromisoformat(now())-datetime.fromisoformat(RESUME)).total_seconds()


def budget():
    import sys
    assert 0<elapsed()<6900
    assert sum(f.stat().st_size for d in (P,R,Path('src/014'),Path('tests/014')) for f in d.rglob('*') if f.is_file())<1536*2**20
    if sys.platform=='win32':
        import ctypes
        data = (ctypes.c_size_t*11)()
        data[0] = ctypes.sizeof(data)
        assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(data),ctypes.sizeof(data))
        assert max(data[1],data[2])<6*2**30



def history():
    import re, subprocess
    hashes = re.findall(r'`([a-f0-9]{64})`',(R/'TASK.md').read_text(encoding='utf8'))
    assert len(hashes)==7
    anchors = dict(zip(['TASK.md','protocol.json','inputs.json','checks.json','decision.csv','mixtures.csv'],hashes[:6]))
    for name,d in anchors.items():
        path = REF/name
        assert sha(path)==d==hashlib.sha256(subprocess.check_output(['git','show',BASE+':'+path.as_posix()])).hexdigest()
    assert anchors['protocol.json']==sha(REF/'protocol.json')
    summary = {}
    for rev,public,private in [('011',PUB,OLD),('012',LAST,PREV),('013',REF,LOG)]:
        meta = read(public/'inputs.json')
        protocol = read(public/'protocol.json')
        report = read(public/'checks.json')
        assert report['passed'] and all(i['passed'] for i in report['checks'])
        assert sha(public/'protocol.json')==meta['protocol']==sha(private/'snapshot/protocol.json')
        for k,v in protocol['frozen'].items():
            assert sha(Path(k))==sha(private/'snapshot'/Path(k).name)==v
        for k,v in report['sha256'].items():
            assert sha(public/k)==v
        for k,v in meta['locks'].items():
            file = private/k
            lock = read(file)
            assert sha(file)==v['sha256'] and lock.get('protocol',meta['protocol'])==meta['protocol']
            for f,h in lock['files'].items():
                assert sha(private/f)==h
        for entry in meta['shards']:
            assert entry['sha256']==report['sha256'][entry['file']] and entry['rows']==1500
        for c in CELLS:
            assert sha(OLD/(c+'.bin'))==hashes[6]
            if rev!='011':
                assert meta['reused'][c]['pool']==sha(OLD/(c+'.pool'))
                assert meta['reused'][c]['permutation']==hashes[6]
        receipt = read(private/'remote.json')
        assert len(receipt['verified'])==(55 if rev=='013' else 49) and receipt['experiment']=={
            '011':'af0eb34f303ac3142a22dc14febb0cc10cbdd18f',
            '012':'2e24109932a118aedd81566244faacc6e345c1f0',
            '013':'f3e37a03daf68e0918499f0830ad18cd093437ee'}[rev]
        numbers = [len(protocol['frozen']),len(report['sha256']),len(meta['shards']),len(meta['locks'])]
        assert numbers==([19,32,16,7] if rev=='013' else [16,28,16,6] if rev=='012' else [15,28,16,7])
        summary[rev] = dict(counts=numbers,locks={k:v['sha256'] for k,v in meta['locks'].items()},
                            receipt=receipt['experiment'])
    return dict(anchors=anchors,history=summary,permutation=hashes[6])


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


def blocks(c):
    for b in range(4):
        yield b,f'{c}-b{b}'
