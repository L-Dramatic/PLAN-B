"""PLAN-B 022 provenance and local resources."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import sys,os,json,hashlib,stat,ctypes as ct,pickle

P,R = Path('.private/022'),Path('reports/022')
BJ = timezone(timedelta(hours=8))
START = datetime.fromisoformat('2026-12-27T07:02:51+08:00')
BASE = '4dbb2c549cc490d7f60cc2021d9d10c7ecad6ea3'
REV = 'dfc397923191a0ec3813b0feec74d94709a1619c'
GIT = '2bd66456403a55e5d8b2ea4e18717fd064142aaa'
STAGES = 'metadata freeze fetchA stageA fetchB stageB results rebuild'.split()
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
    return sum(f.stat().st_size for d in (P,R,Path('src/022'),Path('tests/022')) for f in d.rglob('*') if f.is_file())


def budget():
    if not __debug__ or not 0<elapsed()<9560:
        raise RuntimeError('time or assertions')
    assert peak()<7*2**30 and disk()<3700*2**20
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
STUDENTS=['gemma-2-2b','lfm2.5-1.2b','qwen2.5-1.5b','smollm3-3b']
CELLS=['11','12','21','22']
SEED=22022
ROOT='https://huggingface.co/datasets/vashistht/rollout-reuse/resolve/'+REV+'/'
TEACH='positive_curriculum_teacher_top1.jsonl'
A=[f'rollouts/{s}.jsonl' for s in range(1,235)]+[TEACH]
B=[f'grape/{folder}{j}.jsonl' for j in STUDENTS for folder in ['scores/','']]
def raw(name):
    assert name in A+B
    return P/'raw'/name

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
