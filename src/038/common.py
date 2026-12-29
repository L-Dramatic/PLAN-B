"""Offline controls and metering, including Windows resource checks used in PLAN-B."""
import ctypes,datetime,hashlib,json,os,sys,time,traceback,csv
from pathlib import Path
P=Path('.private/038')
OUT=Path('reports/038')
OLD=Path('.private/033')
REF=Path('reports/033')
SEED=38038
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


HIST=Path('reports/035')
SCOPES={'new_map':['new.map'],'new_features':['new.f32','new.scores'],
        'guard_map':['guard.map'],'guard_features':['guard.f32','guard.scores'],'analysis':['edges.jsonl']}
def slots():
    return [(f,k) for f in range(4) for k in 'PJL']

def tag(f,k):
    return f'{f}_{k}'

def safe(num,name):
    file=Path('.private')/num/name
    assert file.resolve(strict=True)==Path.cwd()/file and file.is_file() and not file.is_symlink()
    return file

PRIOR=Path('reports/037')
def inputs():
    assert digest(PRIOR/'inputs.json')=='72b22560f038902df1724e0e246ea68b10f21fec8031470f64fd0eeabd437379'
    assert digest(PRIOR/'checks.json')=='58408eac9ee99e70cb12eb7a199c1a8db536034284076887aa1b20b5945c3050'
    out=read(PRIOR/'inputs.json')
    for num,groups in [('033',SCOPES),('035',{'analysis':['questions.jsonl','edges.jsonl']}),('037',{'main':['scored.json','IF.json']})]:
        ref=Path('reports')/num
        meta=read(ref/'checks.json')
        checks=meta['stage_hashes' if num=='033' else 'seals']
        root=safe(num,'lock.json')
        protocol=digest(ref/'protocol.json')
        assert read(root)['sha256']==meta['protocol']==protocol
        actual=dict(protocol=protocol,sha256=digest(root))
        if num=='037':
            out['roots'][num]=actual
            out['locks']['037/main']='f54d001194dec5639ec2d46b0381c35a6674600bbe6d31fa2e794c35b68a3fbc'
        assert out['roots'][num]==actual
        for stage,files in groups.items():
            lk=safe(num,stage+'.lock')
            assert digest(lk)==checks[stage]==out['locks'][num+'/'+stage]
            spec=read(lk)
            assert spec.get('protocol',protocol)==protocol
            for file in files:
                f=safe(num,file)
                v=dict(stage=stage,size=f.stat().st_size,sha256=digest(f))
                assert v['sha256']==spec['files'][file],(f,spec['files'][file],v)
                if num=='037':
                    out['files'][num+'/'+file]=v
                assert out['files'][num+'/'+file]==v,(f,v)
    return out

def source(name,num='033'):
    lock()
    meta=read(OUT/'inputs.json')['files'][num+'/'+name]
    if num=='037' or name in ('edges.jsonl','questions.jsonl'):
        require_score()
    elif name.startswith('guard'):
        verify('fits')
    elif not name.startswith('new.'):
        raise PermissionError(name)
    file=safe(num,name)
    assert digest(file)==meta['sha256']
    return file

def require_score():
    assert (P/'blind.lock').is_file()
    verify('blind')

def snapshot():
    assert digest(OUT/'TASK.md')=='073a5fe2902df72b152ee647da3605ee40be90406e329bad8c374f93d9f22434'
    return {p.as_posix():digest(p) for p in [OUT/'TASK.md',OUT/'inputs.json',
        *sorted(Path('src/038').glob('*.py')),*sorted(Path('tests/038').glob('*.py'))]}

def lock():
    guard()
    assert digest(OUT/'protocol.json')==read(P/'lock.json')['sha256']
    assert read(OUT/'protocol.json')['frozen']==snapshot()
    assert os.environ['CUDA_VISIBLE_DEVICES']=='-1'

def seal(name,files):
    write(P/(name+'.lock'),dict(at=now(),protocol=digest(OUT/'protocol.json'),files={f:digest(P/f) for f in files}))

def verify(name):
    seal_data=read(P/(name+'.lock'))
    assert seal_data['protocol']==digest(OUT/'protocol.json')
    for f,h in seal_data['files'].items():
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
    assert os.environ['CUDA_VISIBLE_DEVICES']=='-1' and os.environ['PYTHONHASHSEED']=='38038'
    assert np.__version__=='2.1.2' and np.__config__.CONFIG['Build Dependencies']['blas']['name']=='scipy-openblas'
    assert 'torch' not in sys.modules and __debug__ and sys.dont_write_bytecode
    random.seed(SEED)
    np.random.seed(SEED)
    np.seterr(divide='raise',invalid='raise',over='raise',under='ignore')
    guard()

def access(stage):
    # Observe all opens in project private storage. Limit upstream access by phase.
    root=Path.cwd()/'.private'
    scope=set()
    if stage in ('preflight','freeze'):
        scope={'033/lock.json','035/lock.json','035/analysis.lock','035/questions.jsonl','035/edges.jsonl'}
        for key,files in SCOPES.items():
            scope.add('033/'+key+'.lock')
            scope.update('033/'+x for x in files)
    if stage=='build':
        scope={'033/new.'+x for x in ('map','scores','f32')}
    if stage=='route':
        scope={'033/guard.'+x for x in ('map','scores','f32')}
    if stage=='score':
        scope={'033/edges.jsonl','035/questions.jsonl','035/edges.jsonl'}
    if stage in ('score','preflight','freeze'):
        scope.update({'037/scored.json','037/IF.json'})
    if stage in ('preflight','freeze'):
        scope.update({'037/main.lock','037/lock.json'})
    events=[]
    def audit(event,args):
        if event!='open' or not isinstance(args[0],str):
            return
        p=Path(os.path.abspath(args[0]))
        if not p.is_relative_to(root):
            return
        name=p.relative_to(root).as_posix()
        events.append([name,args[1]])
        if not name.startswith('038/'):
            assert name in scope
        elif stage.startswith('fit_') and args[1]=='r':
            f=stage.split('_')[1]
            assert p.name.startswith(stage[4:]+'.') or p.name in ['clock.json','lock.json','blocks'+f+'.npy','train'+f+'.npy','train'+f+'.lock']
        elif stage=='predict':
            assert not (name.endswith('.layout') or 'train' in p.name or 'edges' in p.name)
    sys.addaudithook(audit)
    return events
