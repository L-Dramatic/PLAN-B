"""Offline PLAN-B 027. Reuse only local resource helpers from PLAN-B 026."""
import collections, csv, ctypes, datetime, hashlib, io, json, math, os, sys, time
from pathlib import Path
P=Path('.private/027')
R=Path('reports/027')
OLD=Path('.private/026')
ROOT=Path.cwd().resolve()
CACHE=Path('.private/022/raw')
ANCHOR=1349646.413465
TASK='2a42de85964bc046b4802476306629d73fa2c1e101b88a0d06508a8c0a6fe44a'
N=10378
EOS='<|endoftext|>'
EID=151643
assert __debug__ and sys.dont_write_bytecode

def now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()

def elapsed():
    return time.monotonic()-ANCHOR

def peak():
    class Info(ctypes.Structure):
        _fields_=[('cb',ctypes.c_uint32),('fault',ctypes.c_uint32)]+[(str(i),ctypes.c_size_t) for i in range(8)]
    info=Info()
    info.cb=ctypes.sizeof(info)
    h=ctypes.c_void_p(-1)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(h,ctypes.byref(info),info.cb)
    mask=ctypes.c_size_t()
    assert ctypes.windll.kernel32.GetProcessAffinityMask(h,ctypes.byref(mask),ctypes.byref(ctypes.c_size_t()))
    assert mask.value.bit_count()<=4
    return getattr(info,'0')

def budget():
    assert 0<=elapsed()<9900
    assert peak()<(1800 if os.getpid()!=int(os.environ.get('MAIN27',os.getpid())) else 2400)*1024**2

def sha(b):
    return hashlib.sha256(b).hexdigest()

def get(p):
    return json.loads(p.read_bytes())

def dump(p,obj):
    assert p.resolve().is_relative_to(ROOT/P) or p.resolve().is_relative_to(ROOT/R)
    with p.open('xb') as out:
        out.write((json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode())

def log(name,**row):
    with (P/name).open('a',encoding='utf8') as out:
        print(json.dumps(dict(at=now(),**row)),file=out,flush=True)

def csvwrite(p,rows):
    with p.open('x',encoding='utf8',newline='') as out:
        it=iter(rows)
        first=next(it)
        w=csv.DictWriter(out,list(first),lineterminator='\n')
        w.writeheader()
        w.writerow(first)
        w.writerows(it)

def csvread(p):
    with p.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))

def snapshot():
    assert sha((R/'TASK.md').read_bytes())==TASK
    return {p.as_posix():sha(p.read_bytes()) for p in [R/'TASK.md',*sorted(Path('src/027').glob('*.py')),
                                                        *sorted(Path('tests/027').glob('*.py'))]}


def disable_network():
    def prohibit(event,args):
        if event in ('socket.connect','socket.getaddrinfo','socket.sendto','socket.bind'):
            raise PermissionError('offline')
    sys.addaudithook(prohibit)
disable_network()

def verify():
    public=Path('reports/026')
    for name,digest in [('manifest','df8e5be71b32e13ba9071f590fca513ee18b3f13a41284e2aa339489365009e9'),
                        ('inputs','b7497ca6ff4741d7e41acd79365c64173883bab40f3422bd27ef7492773f5b3d')]:
        assert sha((public/(name+'.json')).read_bytes())==digest
    for path,d in get(public/'manifest.json')['files'].items():
        assert sha(Path(path).read_bytes())==d
    old=get(public/'inputs.json')
    files=old['files']
    assert old['revision']=='dfc397923191a0ec3813b0feec74d94709a1619c'
    assert [m['path'] for m in files]==[f'math/t1/rollouts/{i}.jsonl' for i in range(1,235)]
    assert sum(m['size'] for m in files)==691385400 and sum(m['observed'] for m in files)==239592
    return dict(source=old['source'],revision=old['revision'],files=files,tokenizer='Qwen/Qwen2.5-1.5B',
                version=old['tokenizer']['revision'],sha256=old['tokenizer']['sha256'],bytes=7031645)

def tokenizer():
    import tokenizers
    assert tokenizers.__version__=='0.22.1'
    f=OLD/'tokenizer.json'
    assert f.resolve()==ROOT/f and f.stat().st_size==7031645
    assert sha(f.read_bytes())=='c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539'
    t=tokenizers.Tokenizer.from_file(str(f))
    t.no_padding()
    t.no_truncation()
    assert t.padding is None and t.truncation is None and t.token_to_id(EOS)==EID
    return t

def lock():
    budget()
    assert all(os.environ[k]=='1' for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','RAYON_NUM_THREADS'))
    assert os.environ['TOKENIZERS_PARALLELISM']=='false'
    f=R/'protocol.json'
    assert sha(f.read_bytes())==get(P/'lock.json')['sha256']
    freeze=get(f)
    assert freeze['frozen']==snapshot() and freeze['at']<now()
    assert verify()==get(R/'inputs.json') and sha((R/'inputs.json').read_bytes())==freeze['inputs']

def lines(step,meta):
    budget()
    f=CACHE/meta['path'].removeprefix('math/t1/')
    assert f.resolve()==ROOT/CACHE/'rollouts'/f'{step}.jsonl'
    with f.open('rb') as src:
        b=src.read(meta['size']+1)
    assert len(b)==meta['size'] and sha(b)==meta['actual']
    rows=io.BytesIO(b).readlines()
    assert len(rows)==meta['observed']
    return rows
