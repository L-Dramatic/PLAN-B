"""PLAN-B 024 provenance and local resources."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import sys,os,json,hashlib,stat,ctypes as ct,pickle

P,R = Path('.private/024'),Path('reports/024')
BJ = timezone(timedelta(hours=8))
START = datetime.fromisoformat('2026-12-27T19:22:11+08:00')
BASE = '4c11643cf29065a632fa74fdfec0572c9160277b'
REV = 'dfc397923191a0ec3813b0feec74d94709a1619c'
GIT = '2bd66456403a55e5d8b2ea4e18717fd064142aaa'
STAGES = 'freeze A B0 B1 B2 B3 plans select C results rebuild'.split()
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
    return sum(f.stat().st_size for d in (P,R,Path('src/024'),Path('tests/024')) for f in d.rglob('*') if f.is_file())


def budget():
    if not __debug__ or not 0<elapsed()<9560:
        raise RuntimeError('time or assertions')
    assert peak()<7*2**30 and disk()<2800*2**20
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
TEACH='positive_curriculum_teacher_top1.jsonl'
A=[f'rollouts/{s}.jsonl' for s in range(1,235)]+[TEACH]
B=[f'grape/{folder}{j}.jsonl' for j in STUDENTS for folder in ['scores/','']]
def csvout(p,rows):
    out=io.StringIO()
    w=csv.DictWriter(out,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    put(p,out.getvalue().encode())

def log(p,r):
    with p.open('a',encoding='utf8') as f:
        f.write(json.dumps(dict(at=now(),**r))+'\n')

from collections import Counter,defaultdict,deque
from fractions import Fraction as F
RAW=Path('.private/022/raw')
FIX='K3 T1ref T2ref Flip Gap Hash'.split()
PURE=['T1ref','T2ref','Hash']
DYN=['P24','Flip','Gap']
RULES=['P24',*FIX,'K2','K4','Full']
SW=PURE+DYN
SCORE=B[::2]
GOLD=B[1::2]
BANDS=['1','2','3','4-7','8-15','16+']
RANKS=['1','2','3','4','5+']

def band(n):
    return BANDS[sum(n>i for i in [1,2,3,7,15])]

def support(count):
    return count['C']>=147 and count['V']>0

def rows(path):
    with path.open('rb') as f:
        for line in f:
            yield json.loads(line)

def fence(root,allowed):
    # Python file audit, scoped to the private tree, not a system sandbox.
    root=root.resolve()
    allowed={(root/k).resolve() for k in allowed}
    assert all(p.is_relative_to(root) for p in allowed)
    events=Counter()
    def check(event,args):
        if event!='open' or isinstance(args[0],int):
            return
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(root) or (p.is_relative_to(Path('.private').resolve()) and not p.is_relative_to(P.resolve())):
            if p not in allowed or args[2] & (os.O_WRONLY|os.O_RDWR|os.O_TRUNC|os.O_CREAT):
                events['denied']+=1
                raise PermissionError('outside stage')
            events[p.relative_to(root).as_posix()]+=1
    sys.addaudithook(check)
    return events

def verify(k,pin):
    assert k in A+B
    f=RAW/k
    assert f.resolve()==Path.cwd()/f and f.is_file()
    with f.open('rb') as src:
        n=sum(1 for _ in src)
    found=dict(path='math/t1/'+k,observed=n,size=f.stat().st_size,actual=sha(f))
    assert all(found[x]==pin[x] for x in found)
    return found

def open_stage(stage,allowed,cfg):
    ev=fence(RAW,allowed)
    log(P/'first.jsonl',dict(stage=stage,scope=len(allowed)))
    found=[verify(k,cfg['inputs'][k]) for k in allowed]
    save(P/(stage+'.inputs.json'),found)
    return ev

def end_stage(stage,ev,allowed):
    assert set(ev)==set(allowed)
    save(P/(stage+'.access.json'),dict(end=now(),opens=ev,denied=ev['denied']))
    return [stage+'.inputs.json',stage+'.access.json']
import subprocess as sp
def worker(kind,request,probe=False):
    proc=sp.run([sys.executable,'-I','-B','src/024/worker.py',kind]+(['probe'] if probe else []),
        input=json.dumps(request,separators=(',',':'),allow_nan=False).encode(),stdout=sp.PIPE,check=True,timeout=60)
    return json.loads(proc.stdout)

def batch_view(items):
    view=defaultdict(dict)
    for q,z in items.items():
        if z['n']>=4:
            view[z['batch_id']][q]=[z['h'],z['hash'],z['t'],z['cost'][2],z['cost'][3]]
    return view

def make_plan(items,k,feature=None,probe=False):
    depths={q:(0 if z['n']==1 else min(z['n'],dict(K2=2,K4=4,Full=z['n']).get(k,3))) for q,z in items.items()}
    pairs=[]
    if k in SW:
        batches=batch_view(items)
        if k in DYN:
            for batch in batches.values():
                for q,line in batch.items():
                    line.append(feature[q])
        pairs=worker(k,batches,probe)
        for bid,a,b,strict,cheap in pairs:
            if strict and cheap:
                assert depths[a]==depths[b]==3
                depths[a],depths[b]=4,2
    return depths,pairs
