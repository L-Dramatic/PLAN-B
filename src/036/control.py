"""036 offline controls. No imports from previous rounds."""
import csv, ctypes, datetime, hashlib, json, os, sys, time
from pathlib import Path
P=Path('.private/036')
R=Path('reports/036')
old=Path('reports/035')
def now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()

def read(p):
    return json.loads(p.read_bytes())

def sha(p):
    with p.open('rb') as src:
        return hashlib.file_digest(src,'sha256').hexdigest()

def save(p,data):
    with p.open('xb') as out:
        out.write((json.dumps(data,indent=2,default=str,ensure_ascii=False)+'\n').encode())

def table(p,rows):
    with p.open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def guard():
    assert __debug__ and sys.dont_write_bytecode
    assert os.getenv('PYTHONHASHSEED')=='36036' and os.getenv('CUDA_VISIBLE_DEVICES')=='-1'
    elapsed=time.monotonic()-read(P/'clock.json')['start']
    assert 0<=elapsed<6000
    proc=ctypes.c_void_p(-1)
    mask=ctypes.c_size_t()
    assert ctypes.windll.kernel32.GetProcessAffinityMask(proc,ctypes.byref(mask),ctypes.byref(ctypes.c_size_t()))
    assert 1<=mask.value.bit_count()<=4
    class Mem(ctypes.Structure):
        _fields_=[('size',ctypes.c_uint32),('fault',ctypes.c_uint32),('v',ctypes.c_size_t*8)]
    m=Mem()
    m.size=ctypes.sizeof(m)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(proc,ctypes.byref(m),m.size)
    disk=sum(f.stat().st_size for d in [P,R,Path('src/036'),Path('tests/036')] for f in d.rglob('*') if f.is_file())
    assert max(m.v[0],m.v[7])<4*2**30 and disk<512*2**20
    return dict(at=now(),elapsed=elapsed,mask=mask.value,peak_ws=m.v[0],peak_commit=m.v[7],bytes=disk,cpu=time.process_time())

def safe(name):
    assert name in ['035/lock.json','035/analysis.lock','035/questions.jsonl','033/lock.json','033/new_map.lock','033/new.map']
    p=Path('.private')/name
    assert p.resolve(strict=True)==Path.cwd()/p and p.is_file() and not p.is_symlink()
    return p

def inputs():
    info=read(old/'inputs.json')
    result={}
    for num,stage,file,anchor in [('035','analysis','questions.jsonl',read(old/'checks.json')['seals']['analysis']),
                                   ('033','new_map','new.map',info['locks']['new_map'])]:
        root=safe(num+'/lock.json')
        lk=safe(num+'/'+stage+'.lock')
        protocol=sha(Path('reports')/num/'protocol.json')
        assert read(root)['sha256']==protocol and sha(lk)==anchor
        f=safe(num+'/'+file)
        size=f.stat().st_size
        digest=sha(f)
        assert digest==read(lk)['files'][file]
        if num=='035':
            assert anchor=='cacc0bc9ff3835738ceb40d6b13137df706b6d4b576f6d16413e5936694afc80'
            assert protocol==read(old/'checks.json')['protocol']
        else:
            assert protocol==info['protocol'] and anchor==read(Path('reports/033/checks.json'))['stage_hashes'][stage]
            assert size==1811134 and digest=='71b43056409e7d956d6d986c3bade0e26ca308fe95a606bde1d01ebf64ffbe35'
            assert info['files'][file]==dict(stage=stage,size=size,sha256=digest)
        result[file]=dict(round=num,size=size,sha256=digest,protocol=protocol,root=sha(root),stage=stage,seal=anchor)
    return result

def snapshot():
    assert sha(R/'TASK.md')=='63be2fd76d099738c0d6d262f31eb43780022f7bd4e662cf4101a82bf8fcbf7f'
    return {f.as_posix():sha(f) for f in [R/'TASK.md',R/'inputs.json',*sorted(Path('src/036').glob('*.py')),*sorted(Path('tests/036').glob('*.py'))]}

def seal(stage,files):
    dest=P/(stage+'.lock')
    save(dest,dict(meter=guard(),files={f.as_posix():sha(f) for f in files}))
    assert all(sha(Path(p))==x for p,x in read(dest)['files'].items())
    return sha(dest)

def gate():
    guard()
    assert sha(R/'protocol.json')==read(P/'lock.json')['sha256']
    assert snapshot()==read(R/'protocol.json')['frozen'] and inputs()==read(R/'inputs.json')

def offline(event,args):
    if event.startswith('socket.'):
        raise PermissionError('offline')
sys.addaudithook(offline)
if __name__=='__main__':
    print(guard())
    save(R/'inputs.json',inputs())
    print(read(R/'inputs.json'))
