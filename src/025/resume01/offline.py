"""PLAN-B 025 resume01. No upstream requests, no extraction, no writes to old evidence."""
import sys, os, json, hashlib, datetime as dt, time, io, zipfile, stat, zlib, re
from pathlib import Path
from collections import Counter
from types import MappingProxyType

assert __debug__ and sys.dont_write_bytecode
ROOT=Path.cwd().resolve()
HERE=Path(__file__).resolve().parent
OLD=Path('reports/025')
R=OLD/'resume01'
P=Path('.private/025/resume01')
FULL=P/'full'
assert HERE==ROOT/'src/025/resume01'
for path in (R,P,HERE):
    assert path.resolve()==ROOT/path

def sha(b):
    return hashlib.sha256(b).hexdigest()

def get(p):
    return json.loads(p.read_bytes())

def put(p,obj):
    assert p.resolve().parent in [R.resolve(),P.resolve()]
    with p.open('xb') as out:
        out.write((json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())

net=[]
def policy(event,args):
    if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.startfile'):
        net.append(event)
        raise PermissionError('offline')
    if event=='open':
        path,mode,flags=args
        if isinstance(path,(str,bytes)) and flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC):
            f=Path(os.fsdecode(path)).resolve()
            if not any(f.is_relative_to(d.resolve()) for d in (P,R)):
                raise PermissionError('write outside resume01')
sys.addaudithook(policy)

def original():
    assert sha((OLD/'manifest.json').read_bytes())=='61cf6ee275ca631bcd0c6ab29683c463c2372fc7552e99e80f9c88905d34b079'
    old=get(OLD/'manifest.json')['files']
    assert len(old)==16
    for f,d in old.items():
        assert Path(f).resolve()==ROOT/f and sha(Path(f).read_bytes())==d
    protocol=get(OLD/'protocol.json')
    assert len(protocol['frozen'])==7 and all(old[f]==d for f,d in protocol['frozen'].items())
    return protocol

prior=original()
sys.path.insert(0,str(HERE.parent))
import source,model,run,audit,rebuild
import numpy as np
for module in [source,model,run,audit,rebuild]:
    assert Path(module.__file__).resolve()==HERE.parent/(module.__name__+'.py')
assert source.R==OLD
def no_legacy(*args):
    raise PermissionError('legacy read disabled')
source.read=run.read=audit.read=model.read=no_legacy

def check_time():
    log=get(P/'start.json')
    elapsed=time.monotonic()-log['mono']
    assert 0<=elapsed<10399 and elapsed+400.162853<10800
    return elapsed

def version():
    return {p.as_posix():sha(p.read_bytes()) for p in [FULL/'TASK.md',
            *sorted(Path('src/025/resume01').glob('*.py')),*sorted(Path('tests/025/resume01').glob('*.py'))]}

def spec():
    raw=(FULL/'TASK.md').read_bytes()
    assert sha(raw)=='a6a6ea9b77eb5cce806ff0ff5a1166d5f057a137e636211026ea5fe7b95fe325'
    allowed=source.whitelist()
    previous=get(OLD/'inputs.json')['files']
    assert len(previous)==18 and prior['whitelist']==allowed=={e['path']:e['expected'] for e in previous}
    local={e['path']:e['observed'] for e in previous if e['status']=='verified'}
    imported={}
    for line in raw.decode().splitlines():
        if re.match(r'^\| [^|]+ \| [RT] \| ',line):
            _,s,m,name,size,h,_=map(str.strip,line.replace(chr(96),'').split('|'))
            f='evidence/matrices/'+name
            assert allowed[f]==dict(student=s,group=m,sha256=h)
            imported[f]=dict(size=int(size),sha256=h)
    assert len(local)==11 and len(imported)==7 and sum(r['size'] for r in imported.values())==35469
    assert local.keys().isdisjoint(imported) and local.keys()|imported.keys()==allowed.keys()
    return local,imported

BOX=dict(size=36667,sha256='845966c3b82bd8cffa205bc0cd48f1fed298afd8e67a514db9fbb6f038c78358')
def stamp(b):
    return dict(size=len(b),sha256=sha(b),blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())

def validate(b,expected):
    result=stamp(b)
    assert all(result[k]==v for k,v in expected.items()),'input digest or size'
    return result

def archive(data,box,expected,event):
    validate(data,box)
    loaded={}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        directory=z.infolist()
        assert len(directory)==len(expected)==7
        assert {x.filename for x in directory}==set(expected)
        for x in directory:
            f=x.filename
            assert re.fullmatch(r'evidence/matrices/[0-9a-f]{20}\.json\.gz',f) and f==x.orig_filename
            assert not x.is_dir() and not x.flag_bits & 1 and not x.external_attr & 16
            assert stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG)
            assert x.compress_type==zipfile.ZIP_STORED and x.compress_size==x.file_size==expected[f]['size']
        for f in expected:
            event('import_open',f)
            b=z.read(f)
            assert zlib.crc32(b)==z.getinfo(f).CRC
            info=validate(b,expected[f])
            event('import_verified',f,**info)
            loaded[f]=b
    return loaded

def load_all(cache,packet,local,imported,box,event,locked):
    if not locked:
        event('reject','unfrozen')
        raise PermissionError('freeze required')
    assert len(local)==11 and len(imported)==7 and set(local).isdisjoint(imported)
    data={}
    for f,meta in local.items():
        p=cache/f
        assert p.resolve()==cache.resolve()/f and p.resolve().is_relative_to(cache.resolve())
        event('cache_open',f)
        with p.open('rb') as fp:
            b=fp.read(meta['size']+1)
        info=validate(b,meta)
        event('cache_verified',f,**info)
        data[f]=b
    event('package_open','offline_zip')
    with packet.open('rb') as fp:
        b=fp.read(box['size']+1)
    validate(b,box)
    event('package_verified','offline_zip',**box)
    data.update(archive(b,box,imported,event))
    assert len(data)==18
    return MappingProxyType(data)

def wire(data,event):
    def reader(f):
        if f not in data:
            event('reject','outside_whitelist')
            raise PermissionError('unlisted')
        event('memory_read',f,size=len(data[f]),sha256=sha(data[f]))
        return data[f]
    run.read=audit.read=reader
    assert audit.real.__globals__['read'] is reader and run.separate_raw.__globals__['read'] is reader

def output(folder):
    assert folder.resolve()==ROOT/folder
    assert folder.resolve().is_relative_to(P.resolve())
    assert not list(folder.glob('*.csv')) and not (folder/'manifest.json').exists()
    run.R=rebuild.R=folder
    assert source.R==OLD and run.R==rebuild.R

def save_tables(tables,folder):
    output(folder)
    run.write_tables(tables)
    for k,meta in get(folder/'manifest.json').items():
        assert Path(k).name==k and k.endswith('.csv') and sha((folder/k).read_bytes())==meta['sha256']

def compute(data,event,toy=False):
    wire(data,event)
    # Validate the registry-to-path link before decoding any matrix.
    if not toy:
        for f,b in data.items():
            assert source.validate(f,b)==stamp(b)
        reg=audit.registry()
        assert {'evidence/'+e['matrix'] for e in reg.values()}=={k for k in data if k.endswith('.gz')}
        assert all(sha(data['evidence/'+e['matrix']])==e['matrix_sha256'] for e in reg.values())
    rows,cfg,cols,metrics=audit.real()
    other=run.separate_raw()
    assert rows==other==sorted(rows) and len(rows)==1319 and len(cols)==64
    assert len(cfg)==8 and sum(r['n'] for r in cols)==84416
    a=np.asarray(rows,dtype=np.int64)
    assert a.shape==(1319,12)
    tables=model.full(a)
    if not toy:
        run.anchors(tables['summary'])
    b=np.asarray(other,dtype=np.int64)
    rebuild.verify_fit(b,tables['summary'],tables['strata'],tables['diagnostics'],tables['joint'])
    names=[k+str(i) for i in range(4) for k in 'xyb']
    counts=[dict(zip(names+['frequency'],[*row,num])) for row,num in Counter(rows).items()]
    tables.update(configs=cfg,paired_counts=counts,repeat=cols,metrics=metrics)
    check_time()
    boot,idx=model.samples(a)
    tables['bootstrap']=boot
    tables['intervals'],tables['decision']=model.decide(tables['summary'],boot)
    check=rebuild.verify(b,tables,idx)
    assert abs(check['max_balance_error'])<=1e-10
    check.update(author_error=float(max(max(abs(r['computed']-r[k]) for k in ('matrix','registry')) for r in metrics)),
                 edges=dict(Counter(str(row['edge_'+str(i)]) for row in boot for i in range(4))),
                 max_balance_main=float(max(abs(r['residual_'+str(i)]) for r in boot for i in range(4))),
                 distinct=len(counts),rows=len(rows),idx_hash=sha(idx.astype('<i8').tobytes()))
    assert check['max_balance_main']<=1e-10
    check_time()
    return tables,check
