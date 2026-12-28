"""Offline controls and metering, including Windows resource checks used in PLAN-B."""
import ctypes,datetime,hashlib,json,os,sys,time,traceback,csv
from pathlib import Path
P=Path('.private/034')
OUT=Path('reports/034')
OLD=Path('.private/033')
REF=Path('reports/033')
SEED=34034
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


SCOPES={'old_map':['old.map'],'new_map':['new.map'],'guard_map':['guard.map'],
        **{k+'_features':[k+'.scores',k+'.f32'] for k in ['old','new','guard']},
        'final':['weights.json'],'analysis':['questions.jsonl','edges.jsonl']}
def inputs():
    assert digest(REF/'protocol.json')==read(OLD/'lock.json')['sha256']=='4cfc0995e48cdf6905b4ab3e4de55277984be6670012a57fffd3a6f750a83f6c'
    assert digest(REF/'manifest.json')=='396ffdb297fad4cff9f80207eaefc1898a6a25da4353e0eedc64d6226077a2ce'
    checks=read(REF/'checks.json')
    sources={}
    stages={}
    for k,files in SCOPES.items():
        ref=OLD/(k+'.lock')
        assert digest(ref)==checks['stage_hashes'][k],k
        stages[k]=digest(ref)
        for name in files:
            f=OLD/name
            assert f.resolve()==Path.cwd()/f and digest(f)==read(ref)['files'][name],name
            sources[name]=dict(stage=k,size=f.stat().st_size,sha256=digest(f))
    return dict(source='033 CPU cache only',protocol=checks['protocol'],stages=stages,files=sources,
                manifest=digest(REF/'manifest.json'),public_objects=42,frozen_objects=18)

def source(name):
    lock()
    item=read(OUT/'inputs.json')['files'][name]
    k=item['stage']
    assert name in SCOPES[k]
    if not k.startswith('old'):
        verify('fits')
    if k=='analysis':
        verify('blind')
    assert digest(OLD/name)==item['sha256']
    return OLD/name

def snapshot():
    assert digest(OUT/'TASK.md')=='c48f4bef13f309dd4dca429efbf566015cd0756060bef6d5d0912b3465944e75'
    return {p.as_posix():digest(p) for p in [OUT/'TASK.md',OUT/'inputs.json',
        *sorted(Path('src/034').glob('*.py')),*sorted(Path('tests/034').glob('*.py'))]}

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

def meter(stage,fn):
    t=time.monotonic()
    status='ok'
    try:
        guard()
        fn()
    except BaseException as ex:
        status=type(ex).__name__
        log(P/'failures.jsonl',stage=stage,error=status,traceback=traceback.format_exc())
        raise
    finally:
        disk=sum(f.stat().st_size for f in P.rglob('*') if f.is_file())
        log(P/'meter.jsonl',stage=stage,status=status,wall=time.monotonic()-t,cpu=time.process_time(),peak=guard(),
            bytes=disk,elapsed=elapsed())
        assert disk<2*1024**3

def cpu():
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_default_dtype(torch.float64)
    assert os.environ['CUDA_VISIBLE_DEVICES']=='-1' and os.environ['PYTHONHASHSEED']=='34034'
    torch.random.default_generator.manual_seed(SEED)
    __import__('random').seed(SEED)
    torch.use_deterministic_algorithms(True)
    assert torch.get_num_threads()==torch.get_num_interop_threads()==1
