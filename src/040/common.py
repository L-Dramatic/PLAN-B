"""Offline controls and metering, including Windows resource checks used in PLAN-B."""
import ctypes,datetime,hashlib,json,os,sys,time,traceback,csv
from pathlib import Path
P=Path('.private/040')
OUT=Path('reports/040')
MODEL=Path('.private/030/model')
OLD=Path('.private/032')
IF=Path('.private/030')
DATA=OLD/'train-00000-of-00001.parquet'
SEED=33040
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


import random,unicodedata
random.seed(SEED)
R=OUT
sha=digest
MAP='033/new.map'
RAW='032/train-00000-of-00001.parquet'
OLD='033/new.scores'
LEX='039/lexical.json'
ROOT='033/lock.json'
NEW='033/new_map.lock'
FEATURES='033/new_features.lock'
LOCK='039/main.lock'
STAGES=('pins','test','bench','freeze','build','select40','formal','main','history','release')
def csvread(p):
    with p.open(encoding='utf8') as f:
        return list(csv.DictReader(f))
def safe(k):
    f=Path('.private')/k
    assert f.resolve(strict=True)==Path.cwd()/f and f.is_file() and not f.is_symlink()
    return f

def pins():
    def meta(n,k):
        return read(Path('reports')/n/(k+'.json'))
    prior=meta('039','inputs')
    model=meta('033','inputs')
    assert sha(Path('reports/033/inputs.json'))=='856abe4114e9981678d06be2fc2d3abd0b540903dd7ae8d762148cefbd5c65e2'
    assert sha(Path('reports/039/inputs.json'))=='24535ab66786e82a9c60b80bdf6bf72c5ad798dea51cc35b5256da06e19a6fb9'
    data={k:prior['files'][k] for k in (ROOT,NEW,MAP,RAW)}
    assert len(model['model_files'])==7
    data.update({'030/model/'+k:v for k,v in model['model_files'].items()})
    def bind(k,h):
        f=safe(k)
        assert sha(f)==h
        data[k]=dict(size=f.stat().st_size,sha256=h)
    for k,v in data.items():
        assert safe(k).stat().st_size==v['size'] and sha(safe(k))==v['sha256'],k
    assert read(safe(ROOT))['sha256']==sha(Path('reports/033/protocol.json'))
    assert read(safe(NEW))['files']['new.map']==data[MAP]['sha256']
    bind(FEATURES,'09e0b621d027e97233a4db5858836d6485ee6475fe5005d6752c5774b011a104')
    assert data[FEATURES]['sha256']==meta('033','checks')['stage_hashes']['new_features']==meta('038','inputs')['locks']['033/new_features']
    bind(OLD,read(safe(FEATURES))['files']['new.scores'])
    assert data[OLD]['size']==2754842 and data[OLD]['sha256']==meta('038','inputs')['files'][OLD]['sha256']=='71347dbfcaeee57d38c1b48223225de2a945f25e8231c3fe5c93199ed5ffc659'
    bind(LOCK,'a16b58e9e2979fca6069d60996a8261a18996d5d98024969d8c17b196b3f1662')
    assert data[LOCK]['sha256']==meta('039','checks')['seals']['main.lock']
    assert read(safe(LOCK))['protocol']==sha(Path('reports/039/protocol.json'))==meta('039','checks')['protocol']
    bind(LEX,read(safe(LOCK))['files']['lexical.json'])
    return dict(files=data,revision=prior['revision'],source=prior['source'],model=model['model'],model_revision=model['model_revision'])
def snapshot():
    return {f.as_posix():sha(f) for f in [R/'TASK.md',R/'inputs.json',
        *sorted(Path('src/040').glob('*.py')),*sorted(Path('tests/040').glob('*.py'))]}
def lock():
    assert read(P/'freeze.lock')['protocol']==sha(R/'protocol.json')
    assert read(R/'protocol.json')['frozen']==snapshot()
def seal(stage,files):
    write(P/(stage+'.lock'),dict(at=now(),protocol=sha(R/'protocol.json'),files={k:sha(P/k) for k in files}))
def verify(stage,only=None):
    record=read(P/(stage+'.lock'))
    assert record['protocol']==sha(R/'protocol.json')
    for k in only if only else record['files']:
        assert sha(P/k)==record['files'][k],k

def source(stage,k):
    lock()
    if stage=='history':
        verify('main')
        assert k in (LEX,OLD)
        ref=FEATURES if k==OLD else LOCK
    else:
        assert stage=='build' and k in (MAP,RAW)
        ref=NEW if k==MAP else ROOT
    data=read(R/'inputs.json')['files']
    for name in (ref,k):
        assert sha(safe(name))==data[name]['sha256'] and safe(name).stat().st_size==data[name]['size']
    return safe(k)

def check_model():
    for k,v in read(R/'inputs.json')['files'].items():
        if k.startswith('030/model/'):
            assert sha(safe(k))==v['sha256'] and safe(k).stat().st_size==v['size']

def allowed(stage,k):
    if k.startswith('021/env/'):
        return True
    if k.startswith('030/model/'):
        return stage in ('pins','bench','test','select40','formal') and k.split('/')[-1] in (
            'config.json','tokenizer_config.json','special_tokens_map.json','added_tokens.json',
            'chat_template.jinja','tokenizer.json','model.safetensors')
    if k.startswith('040/'):
        return stage!='formal' or k[4:] in (
            'clock.json','freeze.lock','select40.lock','main.ids','main.review','forecast.json','preflight.json',
            'device.jsonl','attempts.jsonl','completed.jsonl','main.scores','main.reverse','main.usage',
            'main.f32','main.review_f32','formal.lock','formal.access')
    return k in {'pins':(ROOT,NEW,MAP,RAW,OLD,FEATURES,LOCK,LEX),'build':(MAP,RAW,ROOT,NEW),
        'history':(OLD,FEATURES,LOCK,LEX)}.get(stage,())

def access(stage):
    root=Path.cwd()/'.private'
    events=[]
    def audit(event,args):
        if event!='open' or not isinstance(args[0],str):
            return
        p=Path(os.path.abspath(args[0]))
        if not p.is_relative_to(root):
            return
        k=p.relative_to(root).as_posix()
        assert allowed(stage,k) and (k.startswith('040/') or args[1]=='r'),(stage,k,args[1])
        if not k.startswith('021/env/'):
            events.append((k,args[1]))
    sys.addaudithook(audit)
    return events
def require_order(stage,previous):
    assert [r['stage'] for r in previous]+[stage]==list(STAGES[:len(previous)+1])
    assert all(r['exit']==0 for r in previous)
def check_route(order,inv,n):
    assert len(order)==len(inv)==n
    assert sorted(order)==list(range(n)) and all(inv[v]==j for j,v in enumerate(order))
def sign(x):
    return int(x>0)-int(x<0)
