"""Offline controls and metering, including Windows resource checks used in PLAN-B."""
import ctypes,datetime,hashlib,json,os,sys,time,traceback,csv
from pathlib import Path
P=Path('.private/033')
OUT=Path('reports/033')
MODEL=Path('.private/030/model')
OLD=Path('.private/032')
IF=Path('.private/030')
DATA=OLD/'train-00000-of-00001.parquet'
SEED=33033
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
    assert 0<=elapsed()<13200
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
    assert max(getattr(m,'0'),getattr(m,'7'))<12*1024**3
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

WHITELIST={'032':{'pool':['pool_positions.json'],'sample':['mapping.json','selection.json','screen.jsonl'],
        'anonymous':['anonymous.jsonl'],'forward':['scores.jsonl'],'verified':['verified.json']},
    '030':{'samples':['mapping.json','anonymous.json','sequences.json','selected.json'],
           'forward':['scores.jsonl'],'analysis':['groups_scored.json']}}

def cache(round_id,name):
    root=Path('.private')/round_id
    [key]=[k for k,entries in WHITELIST[round_id].items() if name in entries]
    f=root/name
    assert f.resolve()==Path.cwd()/f
    if name=='groups_scored.json':
        verify('predictions')
    assert digest(f)==read(root/(key+'.lock'))['files'][name],name
    return f

def inputs():
    old=read(Path('reports/032/inputs.json'))
    assert old['model_revision']=='8c14a4e9e6321deaf572544339b16b8d6bbe8886'
    files=old['model_files']
    assert set(f.name for f in MODEL.iterdir())==set(files) and len(files)==7
    for k,v in files.items():
        f=MODEL/k
        assert f.resolve()==Path.cwd()/f and f.stat().st_size==v['size'] and digest(f)==v['sha256']
    assert files['model.safetensors']['sha256']=='3d69b6b2547da609fabfe9fe21bf7f860bf7ceb5e0bb0a06fcf45005b7076988'
    assert DATA.stat().st_size==old['bytes']==13220800
    assert digest(DATA)==old['sha256']=='a7f66dc407da77e9c4b54b07b807761f6e7ac8906810c30352074c390f8377c1'
    refs={}
    for r,locks in WHITELIST.items():
        root=Path('.private')/r
        proto=digest(Path('reports')/r/'protocol.json')
        assert proto==read(root/'lock.json')['sha256']
        refs[r]=dict(protocol=proto,files=locks)
        for key,entries in locks.items():
            hashes=read(root/(key+'.lock'))['files']
            for k in entries:
                assert k in hashes and (root/k).is_file()
                if k!='groups_scored.json':
                    cache(r,k)
    for key in ['verified','sample']:
        for k,h in read(OLD/(key+'.lock'))['files'].items():
            if k.endswith('.lock'):
                assert digest(OLD/k)==h
    return dict(caches=refs,IF_edges='digest and projection only after predictions',download_bytes=0,
        **{k:old[k] for k in ['model','model_revision','model_files','data','license_per_task','revision','source','bytes','sha256']})

def snapshot():
    assert digest(OUT/'TASK.md')=='43bb957cbcdbef62cf324f224c07fe978363603bac097518ed81d45d97b9fccb'
    return {p.as_posix():digest(p) for p in [OUT/'TASK.md',OUT/'inputs.json',
        *sorted(Path('src/033').glob('*.py')),*sorted(Path('tests/033').glob('*.py'))]}

def lock():
    guard()
    assert digest(OUT/'protocol.json')==read(P/'lock.json')['sha256']
    assert read(OUT/'protocol.json')['frozen']==snapshot()
    assert read(OUT/'protocol.json')['wrapper'].encode()==__import__('views').wrap('{context}','{prompt}').encode()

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
        assert disk<5*1024**3

def cpu():
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_default_dtype(torch.float64)
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    assert not torch.is_grad_enabled() and torch.get_num_threads()==torch.get_num_interop_threads()==1
