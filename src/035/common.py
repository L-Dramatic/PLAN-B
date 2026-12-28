"""Offline controls and metering, including Windows resource checks used in PLAN-B."""
import ctypes,datetime,hashlib,json,os,sys,time,traceback,csv
from pathlib import Path
P=Path('.private/035')
OUT=Path('reports/035')
OLD=Path('.private/033')
REF=Path('reports/033')
SEED=35035
def digest(f):
    with f.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def lines(f):
    with f.open('rb') as rows:
        return [json.loads(x) for x in rows]

def elapsed():
    return time.monotonic()-read(P/'clock.json')['monotonic']
assert __debug__ and sys.dont_write_bytecode

def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.sendto'):
        raise PermissionError('offline')
sys.addaudithook(offline)

def now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()

def guard():
    assert 0<=elapsed()<9600
    assert all(os.environ[k]=='1' for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','RAYON_NUM_THREADS'))
    mask=ctypes.c_size_t()
    proc=ctypes.c_void_p(-1)
    assert ctypes.windll.kernel32.GetProcessAffinityMask(proc,ctypes.byref(mask),ctypes.byref(ctypes.c_size_t()))
    assert mask.value.bit_count()<=4
    class Info(ctypes.Structure):
        _fields_=[('size',ctypes.c_uint32),('fault',ctypes.c_uint32)]+[(str(i),ctypes.c_size_t) for i in range(8)]
    m=Info()
    m.size=ctypes.sizeof(m)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(proc,ctypes.byref(m),m.size)
    assert max(getattr(m,'0'),getattr(m,'7'))<8*1024**3
    return getattr(m,'0')

def read(f):
    return json.loads(f.read_bytes())

def write(f,obj):
    with f.open('xb') as out:
        out.write((json.dumps(obj,default=str,ensure_ascii=False,indent=2)+'\n').encode())

def log(f,**data):
    with f.open('a',encoding='utf8') as out:
        print(json.dumps(dict(at=now(),**data),default=str),file=out)

def sig(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def csvout(f,rows):
    with f.open('x',encoding='utf8',newline='') as out:
        w=csv.DictWriter(out,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


SCOPES={'new_map':['new.map'],'new_features':['new.f32','new.scores'],
        'guard_map':['guard.map'],'guard_features':['guard.f32','guard.scores'],'analysis':['edges.jsonl']}
SCALES=('shared','native')
def slots():
    return [(f,s,k) for f in range(4) for s in SCALES for k in 'KS']

def tag(f,s,k):
    return f'{f}_{s}_{k}'

def safe(name):
    file=OLD/name
    assert file.resolve()==Path.cwd()/file and file.is_file(),name
    return file

def inputs():
    old=read(Path('reports/034/inputs.json'))
    p=digest(REF/'protocol.json')
    assert read(safe('lock.json'))['sha256']==p==old['protocol']
    checks=read(REF/'checks.json')
    src=read(REF/'inputs.json')
    result=dict(protocol=p,revision=src['revision'],model_revision=src['model_revision'],files={},locks={})
    assert src['revision']=='ae256f4aecbce50694d13ec6b5a1726fe3c4972b'
    assert src['model_revision']=='8c14a4e9e6321deaf572544339b16b8d6bbe8886'
    for stage,files in SCOPES.items():
        lk=safe(stage+'.lock')
        h=digest(lk)
        assert h==checks['stage_hashes'][stage]==old['stages'][stage],(stage,h,old['stages'][stage])
        result['locks'][stage]=h
        for f in files:
            file=safe(f)
            v=dict(stage=stage,size=file.stat().st_size,sha256=digest(file))
            assert v==old['files'][f] and v['sha256']==read(lk)['files'][f],(f,v,old['files'][f])
            result['files'][f]=v
    return result

def source(name):
    lock()
    meta=read(OUT/'inputs.json')['files'][name]
    assert name in SCOPES[meta['stage']]
    if name.startswith('guard') or name=='edges.jsonl':
        verify('fits')
    if name=='edges.jsonl':
        verify('blind')
    f=safe(name)
    assert digest(f)==meta['sha256']
    return f

def snapshot():
    assert digest(OUT/'TASK.md')=='f4e9c4f6caa2502aa2458135fe083d08c1375fe3a57a8038286e22600c31e249'
    return {p.as_posix():digest(p) for p in [OUT/'TASK.md',OUT/'inputs.json',
        *sorted(Path('src/035').glob('*.py')),*sorted(Path('tests/035').glob('*.py'))]}

def lock():
    guard()
    assert digest(OUT/'protocol.json')==read(P/'lock.json')['sha256']
    assert read(OUT/'protocol.json')['frozen']==snapshot()
    assert os.environ['CUDA_VISIBLE_DEVICES']=='-1'

def seal(name,files):
    write(P/(name+'.lock'),dict(at=now(),files={f:digest(P/f) for f in files}))

def verify(name):
    for f,h in read(P/(name+'.lock'))['files'].items():
        assert digest(P/f)==h


def savearr(file,x):
    import numpy as np
    assert np.isfinite(x).all()
    with (P/file).open('xb') as f:
        np.save(f,x,allow_pickle=False)

def loadarr(file):
    import numpy as np
    return np.load(P/file,allow_pickle=False)

def init():
    import numpy as np,random
    assert os.environ['CUDA_VISIBLE_DEVICES']=='-1' and os.environ['PYTHONHASHSEED']=='35035'
    assert np.__version__=='2.1.2' and np.__config__.CONFIG['Build Dependencies']['blas']['name']=='scipy-openblas'
    assert 'torch' not in sys.modules and __debug__ and sys.dont_write_bytecode
    random.seed(SEED)
    np.random.seed(SEED)
    np.seterr(divide='raise',invalid='raise',over='raise',under='ignore')
    guard()
