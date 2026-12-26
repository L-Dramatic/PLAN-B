"""Local provenance and budget guards adapted from PLAN-B 017."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import hashlib,json,stat,subprocess,re,sys

P,R = Path('.private/018'),Path('reports/018')
OLD = Path('.private/011')
BASE = 'ebd1a0eaac49f15f2935a5b2d3582deadadac11e'
START = '2026-12-27T02:14:05+08:00'
BJ = timezone(timedelta(hours=8))


def time18():
    return datetime.now(BJ).isoformat()


def budget():
    assert __debug__ and 0<(datetime.now(BJ)-datetime.fromisoformat(START)).total_seconds()<6900
    assert sum(f.stat().st_size for d in [P,R,Path('src/018'),Path('tests/018')] for f in d.rglob('*') if f.is_file())<1536*2**20
    if sys.platform=='win32':
        import ctypes as t
        info = (t.c_size_t*11)()
        info[0] = t.sizeof(info)
        assert t.windll.psapi.GetProcessMemoryInfo(t.c_void_p(-1),t.byref(info),t.sizeof(info))
        assert max(info[1],info[2])<6*2**30
        mask,system = t.c_size_t(),t.c_size_t()
        assert t.windll.kernel32.GetProcessAffinityMask(t.c_void_p(-1),t.byref(mask),t.byref(system))
        assert mask.value.bit_count()<=4


def digest(f):
    with f.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def read(f):
    return json.loads(f.read_bytes())


def put(f,b):
    f.parent.mkdir(parents=True,exist_ok=True)
    with f.open('xb') as out:
        out.write(b)


def save(f,x):
    put(f,(json.dumps(x,ensure_ascii=False,indent=1,default=str)+'\n').encode())


def seal(name,files,last=None):
    budget()
    if last is not None:
        files = list(files)+[P/(last+'.lock.json')]
    f = P/(name+'.lock.json')
    save(f,dict(at=time18(),protocol=digest(R/'protocol.json'),files={k.relative_to(P).as_posix():digest(k) for k in files}))
    for k in list(files)+[f]:
        k.chmod(stat.S_IREAD)
    print(name,time18(),flush=True)


def guard(name):
    budget()
    cfg = read(R/'protocol.json')
    h = digest(R/'protocol.json')
    assert h==digest(P/'snapshot/protocol.json')
    for k,v in cfg['frozen'].items():
        assert digest(Path(k))==v==digest(P/'snapshot'/Path(k).name)
    stack = [P/(name+'.lock.json')]
    while stack:
        t = read(stack.pop())
        assert t['protocol']==h
        for k,v in t['files'].items():
            assert digest(P/k)==v
            if k.endswith('.lock.json'):
                stack.append(P/k)
    return cfg



CELLS = ('H4','H1','A4','A1')


def history():
    text = (R/'TASK.md').read_text('utf8')
    pairs = dict(re.findall(r'`(reports/[^ `]+)` \| `([0-9a-f]{64})`',text))
    hashes = re.findall(r'`([0-9a-f]{64})`',text)
    assert len(pairs)==9 and len(hashes)==13
    for k,v in pairs.items():
        assert digest(Path(k))==v==hashlib.sha256(subprocess.check_output(['git','show',BASE+':'+k])).hexdigest()
    old = read(Path('reports/011/inputs.json'))
    locks = old['locks']
    assert len(locks)==7
    for f,item in locks.items():
        assert digest(OLD/f)==item['sha256']
    raw = dict(zip(CELLS,hashes[-4:],strict=True))
    for c in CELLS:
        assert digest(OLD/(c+'.raw'))==raw[c]==old['download']['files'][c]['sha256']==read(OLD/'download.lock.json')['files'][c+'.raw']
    for name in [c+'.pool' for c in CELLS]+['secret.json']:
        assert digest(OLD/name)==read(OLD/'paired.lock.json')['files'][name]
    last = Path('reports/017')
    manifest = read(last/'checks.json')['sha256']
    for name in ('parameters','patterns','winners','scores','questions','marked'):
        assert digest(last/(name+'.csv'))==manifest[name+'.csv']
    locks17 = {}
    for name,stamp in read(last/'inputs.json')['locks_BJ'].items():
        f = Path('.private/017')/(name+'.lock.json')
        assert read(f)['at']==stamp and read(f)['protocol']==digest(last/'protocol.json')
        locks17[name] = digest(f)
    assert read(Path('reports/011/protocol.json'))['revision']==read(last/'inputs.json')['upstream']=='bec3c220b7cff337efa1bcba308318e74365eb7f'
    return dict(locks17=locks17,public=pairs,raw=raw,verified_locks=len(locks),features=4,mapping=1)


def dump(f,obj):
    import pickle
    put(f,pickle.dumps(obj,protocol=5))


def load(name):
    # Only our own newly written and hash-checked stage outputs.
    import pickle
    with (P/name).open('rb') as stream:
        return pickle.load(stream)
