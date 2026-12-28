"""Offline controls and metering, including Windows resource checks used in PLAN-B."""
import ctypes,datetime,hashlib,json,os,sys,time,traceback,csv
from pathlib import Path
from acquire import P,DATA,REV,TRAIN,SHA,BYTES,SOURCE,CAP,digest
OUT=Path('reports/032')
MODEL=Path('.private/030/model')
SEED=32032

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

def inputs():
    old=read(Path('reports/030/inputs.json'))
    assert old['model_revision']=='8c14a4e9e6321deaf572544339b16b8d6bbe8886'
    source={r['name']:r for r in old['requests']}
    names=['config.json','tokenizer_config.json','special_tokens_map.json','added_tokens.json',
           'chat_template.jinja','tokenizer.json','model.safetensors']
    assert set(f.name for f in MODEL.iterdir())==set(names)
    files={}
    for name in names:
        f=MODEL/name
        assert f.resolve()==Path.cwd()/f and f.stat().st_size==source[name]['size']
        h=digest(f)
        assert h==source[name]['sha256']
        files[name]=dict(size=f.stat().st_size,sha256=h)
    assert files['model.safetensors']['sha256']=='3d69b6b2547da609fabfe9fe21bf7f860bf7ceb5e0bb0a06fcf45005b7076988'
    assert files['tokenizer.json']['sha256']=='aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4'
    assert DATA.stat().st_size==BYTES and digest(DATA)==SHA
    attempts=[read(f) for f in sorted(P.glob('transfer*.json'))]
    body=sum(a['bytes'] for a in attempts)
    assert body<=CAP and len(attempts)<=2
    return dict(data='microsoft/rpr',license_per_task='CDLA-Permissive-2.0',source=SOURCE,revision=REV,
                sha256=SHA,bytes=BYTES,attempts=attempts,body_bytes=body,dependency_bytes=0,
                model=old['model'],model_revision=old['model_revision'],model_files=files)

def snapshot():
    assert digest(OUT/'TASK.md')=='9f5911432bc119b5dd0211bda64f29a6cfce85687c7f90dbed4cd93f3b77a710'
    return {p.as_posix():digest(p) for p in [OUT/'TASK.md',OUT/'inputs.json',
        *sorted(Path('src/032').glob('*.py')),*sorted(Path('tests/032').glob('*.py'))]}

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
            bytes=disk,elapsed=elapsed())
        assert disk<5*1024**3
