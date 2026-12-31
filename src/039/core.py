"""Shared I/O and local integrity controls, PLAN-B 039."""
from pathlib import Path
import json, csv, hashlib, datetime, time, os, sys, unicodedata
P=Path('.private/039')
R=Path('reports/039')
MAP='033/new.map'
RAW='032/train-00000-of-00001.parquet'
OLD='038/scored.json'
LOCK='038/main.lock'
ROOT='033/lock.json'
NEW='033/new_map.lock'
STAGES=('preflight','test','freeze','build','predict','main','history','release')
def now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()
def read(p):
    return json.loads(p.read_bytes())
def write(p,obj):
    with p.open('xb') as f:
        f.write((json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode())
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def sig(v):
    return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def csvout(p,rows):
    with p.open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def csvread(p):
    with p.open(encoding='utf8') as f:
        return list(csv.DictReader(f))
def safe(k):
    f=Path('.private')/k
    assert f.resolve(strict=True)==Path.cwd()/f and f.is_file() and not f.is_symlink()
    return f
def pins():
    meta=read(Path('reports/038/inputs.json'))
    previous=read(Path('reports/038/checks.json'))
    wanted={ROOT:meta['roots']['033']['sha256'],NEW:meta['locks']['033/new_map'],
            LOCK:'5cbf99451e9a7b0c4b7a9e4e4e82e4370ef7ed8490d785fe1af5a4cf8c73d5f2',
            RAW:'a7f66dc407da77e9c4b54b07b807761f6e7ac8906810c30352074c390f8377c1',
            MAP:'71b43056409e7d956d6d986c3bade0e26ca308fe95a606bde1d01ebf64ffbe35'}
    assert previous['seals']['main']==wanted[LOCK]
    assert sha(safe(LOCK))==wanted[LOCK]
    wanted[OLD]=read(safe(LOCK))['files']['scored.json']
    data={}
    for k,h in wanted.items():
        f=safe(k)
        actual=sha(f)
        assert actual==h,(k,actual,h)
        data[k]=dict(sha256=h,size=f.stat().st_size)
    assert data[MAP]['size']==1811134 and data[RAW]['size']==13220800
    assert read(safe(ROOT))['sha256']==meta['roots']['033']['protocol']==sha(Path('reports/033/protocol.json'))
    assert read(safe(NEW))['files']['new.map']==wanted[MAP]==meta['files'][MAP]['sha256']
    assert read(safe(LOCK))['protocol']==previous['protocol']==sha(Path('reports/038/protocol.json'))
    return dict(files=data,revision='ae256f4aecbce50694d13ec6b5a1726fe3c4972b',
        source='Microsoft RPR train, CDLA-Permissive-2.0 per archived 032 and 033. No row redistribution.')
def snapshot():
    return {f.as_posix():sha(f) for f in [R/'TASK.md',R/'inputs.json',
        *sorted(Path('src/039').glob('*.py')),*sorted(Path('tests/039').glob('*.py'))]}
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
def permitted(stage,name):
    return name in {'preflight':{MAP,RAW,OLD,ROOT,LOCK,NEW},'build':{MAP,RAW},'history':{OLD,LOCK}}.get(stage,set())
def source(stage,k):
    assert permitted(stage,k) and stage in ('build','history')
    lock()
    if stage=='history':
        verify('main')
    assert sha(safe(k))==read(R/'inputs.json')['files'][k]['sha256']
    return safe(k)
def access(stage):
    root=Path.cwd()/'.private'
    events=[]
    def audit(event,args):
        if event in ('socket.connect','socket.getaddrinfo','socket.sendto','subprocess.Popen'):
            raise PermissionError(event)
        if event!='open' or not isinstance(args[0],str):
            return
        p=Path(os.path.abspath(args[0]))
        if not p.is_relative_to(root):
            return
        k=p.relative_to(root).as_posix()
        if not k.startswith('039/'):
            assert permitted(stage,k) and args[1]=='r',(stage,k)
        elif stage=='predict':
            assert p.name in ('pairs.jsonl','build.lock','freeze.lock','scores.jsonl','predict.lock','predict.access')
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
