"""Frozen input and resource controls for PLAN-B 026. Run with python -B."""
import collections, csv, ctypes, datetime, hashlib, io, json, math, os, sys, time
from pathlib import Path
import numpy as np
from tokenizer_input import P,now,events,check
R=Path('reports/026')
ROOT=Path.cwd().resolve()
CACHE=Path('.private/022/raw')
PRIOR='cfcfe22c4de0797504edfcf3f2d19c4985df26ec3c4e8b5430d16c6e67a5e256'
TASK='e56d000efaa18f46ecebf6f73a10c602f635e5a7c110102153a1feecbca35243'
ANCHOR=1346505.3608027
N=10378
BASE='e19b2aa0857949006ea166c7b331084ba260b969'
STATES='FPZ'
CELLS=[a+b for a in STATES for b in STATES]
assert __debug__ and sys.dont_write_bytecode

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
    assert peak()<4*1024**3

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
    return {p.as_posix():sha(p.read_bytes()) for p in [R/'TASK.md',*sorted(Path('src/026').glob('*.py')),
                                                        *sorted(Path('tests/026').glob('*.py'))]}

def parts():
    b=Path('reports/024/inputs.json').read_bytes()
    assert sha(b)==PRIOR
    wanted=['math/t1/rollouts/%d.jsonl'%s for s in range(1,235)]
    data=[{k:v[k] for k in ('path','size','observed','actual')} for v in json.loads(b)['files'] if v['path'] in wanted]
    assert [v['path'] for v in data]==wanted
    assert sum(r['observed'] for r in data)==239592 and sum(r['size'] for r in data)==691385400
    return data

def tokenizer_meta():
    import tokenizers
    assert tokenizers.__version__=='0.22.1'
    meta=check((P/'tree').read_bytes(),(P/'tokenizer.json').read_bytes())
    assert meta['blob']=='443909a61d429dff23010e5bddd28ff530edda00'
    return dict(**meta,tokenizers=tokenizers.__version__,cache='package already installed, pinned tokenizer fetched')

def tokenizer():
    from tokenizers import Tokenizer
    tokenizer_meta()
    obj=Tokenizer.from_file(str(P/'tokenizer.json'))
    obj.no_padding()
    obj.no_truncation()
    assert obj.padding is None and obj.truncation is None
    return obj

def lock():
    budget()
    proto=get(R/'protocol.json')
    assert sha((R/'protocol.json').read_bytes())==get(P/'lock.json')['sha256']
    assert proto['frozen']==snapshot() and proto['inputs']==parts() and proto['tokenizer']==tokenizer_meta()
    assert proto['at']<now()

def chunks(phase):
    lock()
    for step,meta in enumerate(parts(),1):
        budget()
        f=CACHE/'rollouts'/f'{step}.jsonl'
        assert f.resolve()==ROOT/f and f.resolve().is_relative_to(ROOT/CACHE)
        log('access.jsonl',phase=phase,step=step,action='open')
        with f.open('rb') as fp:
            b=fp.read(meta['size']+1)
        assert len(b)==meta['size'] and sha(b)==meta['actual']
        lines=io.BytesIO(b).readlines()
        assert len(lines)==meta['observed']
        log('access.jsonl',phase=phase,step=step,action='verified',size=len(b),rows=len(lines),digest=sha(b))
        yield step,lines

def cut(p,c,L):
    assert 0<p<=768 and c>=0
    r=min(p,max(0,L-(c+1)))
    return 'F' if r==p else 'Z' if r==0 else 'P'

def start_loss(p,c,L=2048):
    return max(0,c-(L-p)),int(p+c==L)

def stage(ht,delta,low,hs,long,removed):
    if ht<10 or delta<5:
        return 2
    if low<=0 or ht-hs<=0:
        return 3
    if long>ht/2:
        return 4
    if removed>=.95:
        return 5
    return 6

def disable_network():
    def prohibit(event,args):
        if event in ('socket.connect','socket.getaddrinfo','socket.sendto','socket.bind'):
            raise PermissionError('offline')
    sys.addaudithook(prohibit)
