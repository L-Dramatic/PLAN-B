"""PLAN-B 021 provenance and local resources."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import sys,os,json,hashlib,stat,ctypes as ct,pickle

P,R = Path('.private/021'),Path('reports/021')
BJ = timezone(timedelta(hours=8))
START = datetime.fromisoformat('2026-12-27T06:04:11+08:00')
BASE = '083ba26baf20a0a8cd752f8e6b642d435654b831'
REV = '61b6b417d65fc3a853548fa2caf17a4a8566a2ad'
REPO = 'ftajwar/maxrl_qwen3_4B_base_polaris_rollouts'
STEPS = (*range(1,65),*range(937,1001))
OLD = Path('.private/019')
PUB = Path('reports/019')
HALVES = ('E1','E2','L1','L2')
STAGES = 'freeze select21 teacher acquire student join21 rebuild'.split()
NA = 'NA'


def now():
    return datetime.now(BJ).isoformat()


def elapsed():
    return (datetime.now(BJ)-START).total_seconds()


def peak():
    t = (ct.c_size_t*11)()
    t[0] = ct.sizeof(t)
    assert ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1),ct.byref(t),ct.sizeof(t))
    return t[1]


def disk():
    return sum(f.stat().st_size for d in (P,R,Path('src/021'),Path('tests/021')) for f in d.rglob('*') if f.is_file())


def budget():
    if not __debug__ or not 0<elapsed()<13190:
        raise RuntimeError('time or assertions')
    assert peak()<11*2**30 and disk()<7400*2**20
    a,b = ct.c_size_t(),ct.c_size_t()
    assert ct.windll.kernel32.GetProcessAffinityMask(ct.c_void_p(-1),ct.byref(a),ct.byref(b))
    assert a.value.bit_count()<=4


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def put(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:
        f.write(b)


def save(p,x):
    put(p,(json.dumps(x,ensure_ascii=False,indent=1,default=str)+'\n').encode())


def read(p):
    return json.loads(p.read_bytes())


def dump(name,data):
    with (P/name).open('xb') as f:
        pickle.dump(data,f,protocol=5)


def load(name):
    with (P/name).open('rb') as f:
        return pickle.load(f)


def lock(name,paths,prev=None):
    budget()
    files = [P/k for k in paths]
    if prev:
        files.append(P/(prev+'.lock.json'))
    f = P/(name+'.lock.json')
    save(f,dict(at=now(),protocol=sha(R/'protocol.json'),files={p.relative_to(P).as_posix():sha(p) for p in files}))
    for p in files+[f]:
        p.chmod(stat.S_IREAD)
    print(name,now(),flush=True)


def guard(last):
    budget()
    h = sha(R/'protocol.json')
    assert sha(P/'snapshot/protocol.json')==h
    cfg = read(R/'protocol.json')
    for k,v in cfg['frozen'].items():
        assert sha(Path(k))==sha(P/'snapshot'/Path(k).name)==v
    stack = [last+'.lock.json']
    while stack:
        row = read(P/stack.pop())
        assert row['protocol']==h
        for k,v in row['files'].items():
            assert sha(P/k)==v
            if k.endswith('.lock.json'):
                stack.append(k)
    return cfg


import csv,io,time,math
CELLS = ['E1L1','E1L2','E2L1','E2L2']
EOS = 151643
MODEL = 'Qwen/Qwen3-0.6B-Base'
MREV = 'da05741fc6420bf928f7e1eaacd5210b8a4c1b64'
WEIGHT = 'cd2a512003e2f9f3cd3c32a9c3573f820bb28c940f73c57b1ddaa983d9223eba'
SEED = 21021
EDGES = [('W',1,2),('X1',0,1),('X2',0,2)]

def csvout(p,rows):
    out=io.StringIO()
    w=csv.DictWriter(out,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    put(p,out.getvalue().encode())

def log(p,r):
    with p.open('a',encoding='utf8') as f:
        f.write(json.dumps(dict(at=now(),**r))+'\n')

def sign(v):
    return int(v>0)-int(v<0)
