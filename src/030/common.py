"""Offline controls and metering, including Windows resource checks used in PLAN-B."""
import ctypes,datetime,hashlib,json,os,sys,time,traceback,csv
from pathlib import Path
from acquire import P,MODEL,DATA,REV,BENCH,BLOB,HASH,INFO,ID,CFG,history,path,digest,blob
OUT=Path('reports/030')
START=1357902.3965782
SEED=30030
assert __debug__ and sys.dont_write_bytecode

def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.sendto'):
        raise PermissionError('offline')
sys.addaudithook(offline)

def now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()

def guard():
    assert 0<=time.monotonic()-START<13200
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

def inputs():
    recs=[v for v in history() if v['event']=='end']
    total=sum(v['bytes'] for v in recs)
    assert total<=2684354560
    assert all(sum(z['name']==v['name'] for z in recs)<=2 for v in recs)
    names={v['name'] for v in recs if v['verified']}
    assert set(HASH).union([BENCH,INFO,'config.json','tokenizer_config.json'])<=names
    assert names<=set(HASH).union([BENCH,INFO],CFG)
    for v in recs:
        if v['verified']:
            name=v['name']
            f=path(name)
            assert f.resolve()==Path.cwd()/f and f.stat().st_size==v['size']
            assert digest(f)==v['sha256']==HASH.get(name,v['sha256'])
    assert blob(P/BENCH)==BLOB and read(P/INFO)['sha']==REV
    return dict(model=ID,model_revision=REV,data='thu-coai/IF-RewardBench',data_revision=DATA,
                data_blob=BLOB,body_bytes=total,dependency_bytes=0,requests=recs)

def snapshot():
    assert digest(OUT/'TASK.md')=='172dcf0d8ba8cba4f37d20469af62ab22bfe6cfc9929e6b793cdbd061740ec23'
    return {p.as_posix():digest(p) for p in [OUT/'TASK.md',OUT/'inputs.json',
        *sorted(Path('src/030').glob('*.py')),*sorted(Path('tests/030').glob('*.py'))]}

def lock():
    guard()
    assert digest(OUT/'protocol.json')==read(P/'lock.json')['sha256']
    assert read(OUT/'protocol.json')['frozen']==snapshot()
    assert read(OUT/'inputs.json')==inputs()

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
            bytes=disk,elapsed=time.monotonic()-START)
        assert disk<8*1024**3
