"""Two-stage provenance guards. No reads of V cache on the D branch."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import hashlib,json,stat,subprocess,re,sys

P,R = Path('.private/016'),Path('reports/016')
D,V = Path('.private/009'),Path('.private/011')
BASE = '8b9348a3d247756a794469cfd0d6530268b2c657'
START = '2026-12-27T01:06:51+08:00'
BJ = timezone(timedelta(hours=8))


def time16():
    return datetime.now(BJ).isoformat()


def budget():
    assert __debug__ and 0<(datetime.now(BJ)-datetime.fromisoformat(START)).total_seconds()<6900
    assert sum(f.stat().st_size for d in [P,R,Path('src/016'),Path('tests/016')] for f in d.rglob('*') if f.is_file())<1536*2**20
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


def anchors():
    text = (R/'TASK.md').read_text('utf8')
    pairs = dict(re.findall(r'`(reports/[^ `]+)` \| `([0-9a-f]{64})`',text))
    hashes = re.findall(r'`([0-9a-f]{64})`',text)
    assert len(pairs)==8 and len(hashes)==13
    for k,v in pairs.items():
        assert digest(Path(k))==v==hashlib.sha256(subprocess.check_output(['git','show',BASE+':'+k])).hexdigest()
    return dict(public=pairs,D=hashes[5],permutation=hashes[6],H4=hashes[10],A4=hashes[11],Vstream=hashes[12])


def previous(i):
    r = Path('reports')/i
    p = Path('.private')/i
    meta = read(r/'inputs.json')
    checks = read(r/'checks.json')
    assert checks['passed'] and digest(r/'protocol.json')==meta['protocol']==digest(p/'snapshot/protocol.json')
    for k,v in read(r/'protocol.json')['frozen'].items():
        assert digest(Path(k))==digest(p/'snapshot'/Path(k).name)==v
    for k,v in meta['locks'].items():
        assert digest(p/k)==v['sha256']
    parts = [x for x in meta['shards'] if x['file'].startswith(('repeat/H4-','repeat/A4-') if i=='011' else 'repeat/')]
    assert len(parts)==(8 if i=='011' else 20)
    for x in parts:
        f = x['file']
        assert digest(r/f)==checks['sha256'][f]==x['sha256']
    return dict(locks=len(meta['locks']),shards=len(parts))


def history(stage,cfg):
    h = cfg['anchors']
    if stage=='D':
        logs = {i:previous(i) for i in ('009','015')}
        for f in ['features.json','gold.json','map.json']:
            assert digest(D/f)==read(D/'input.lock.json')['files'][f]
        assert digest(D/'processed.json')==h['D'] and digest(D/'permutations.bin')==h['permutation']
        assert read(Path('reports/009/inputs.json'))['permutation']['sha256']==h['permutation']
    else:
        assert stage=='V' and cfg['V_authorized'] and guard('D_pass')['V_authorized']
        assert read(P/'D_status.json')['passed']
        logs = {'011':previous('011')}
        for c in ['H4','A4']:
            assert digest(V/(c+'.raw'))==h[c]==read(V/'download.lock.json')['files'][c+'.raw']
            for ext in ['.pool','.bin']:
                assert digest(V/(c+ext))==read(V/'paired.lock.json')['files'][c+ext]
            assert digest(V/(c+'.bin'))==h['Vstream']
    return logs


def seal(name,files,last=None):
    budget()
    if last is not None:
        files = list(files)+[P/(last+'.lock.json')]
    f = P/(name+'.lock.json')
    save(f,dict(at=time16(),protocol=digest(R/'protocol.json'),files={k.relative_to(P).as_posix():digest(k) for k in files}))
    for k in list(files)+[f]:
        k.chmod(stat.S_IREAD)
    print(name,time16(),flush=True)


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
