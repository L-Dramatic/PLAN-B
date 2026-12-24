"""File formats and locks only. Historical inputs are read-only."""
import csv, json, stat, hashlib
from pathlib import Path
from datetime import datetime, timezone, timedelta

P = Path('.private/008')
R = Path('reports/008')
MODELS = ('M14','G20')


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def save(p,data):
    with p.open('x',encoding='utf8',newline='\n') as f:
        json.dump(data,f,default=str,ensure_ascii=False,allow_nan=False,indent=1)
        f.write('\n')


def check(ok,code,*detail):
    if not ok:
        f = P/'first_failure.json'
        if not f.exists():
            save(f,[now(),code,detail])
        raise ValueError(code)


def seal(stage,files):
    p = P/(stage+'.lock.json')
    save(p,dict(time=now(),protocol=sha(R/'protocol.json'),
                files={x.relative_to(P).as_posix():sha(x) for x in files}))
    for x in files+[p]:
        x.chmod(stat.S_IREAD)


BASE = '02502bf2a11019c94ffe70249b1d0744e8f763e3'
DS = ('AIME','BRUMO')
REG = ('WR','NR')
OUT = P/'public'


def history():
    import subprocess,re
    task = (R/'TASK.md').read_text(encoding='utf8')
    hashes = re.findall(r'^[a-f0-9]{64}$',task,re.M)
    check(len(hashes)==9,'anchors')
    hist = read(Path('reports/005/inputs.json'))['history']
    info = {}
    for i,k in enumerate(('004','005','006','007')):
        r = Path('reports')/k
        old = Path('.private')/k
        names = ['protocol.json','inputs.json','checks.json']
        anchors = hist['anchors'] if not i else dict(zip(names,hashes[3*i-3:3*i]))
        for name in names:
            p = r/name
            blob = subprocess.check_output(['git','show',BASE+':'+p.as_posix()])
            check(sha(p)==anchors[name]==hashlib.sha256(blob).hexdigest(),'historical Git object',p)
        inp,checks = read(r/'inputs.json'),read(r/'checks.json')
        check(inp['protocol']==anchors[names[0]] and checks['passed'],'006/007 status',k)
        shards = {}
        for x in inp['shards']:
            name = x['file']
            if name=='pool.csv' or name.startswith('repeat/'):
                f = r/name
                check(sha(f)==x['sha256']==checks['sha256'][name] and f.stat().st_size==x['bytes']
                      and len(f.read_bytes().splitlines())==x['rows']+1 and name not in shards,'old shard',k,name)
                shards[name] = x['sha256']
        check(len(shards)==(25,49,49,96)[i],'file count',k)
        locks = {}
        for stage in (['admission'],['pool','main'],['fees','pool','new1','new2'],[])[i]:
            f = old/(stage+'.lock.json')
            lock = read(f)
            check(sha(f)==inp['locks'][f.name]['sha256'] and lock['protocol']==anchors['protocol.json'],'lock',f)
            if not i:
                check(hist['locks'][f.name]['sha256']==sha(f),'admission binding')
            for name,h in lock['files'].items():
                check(sha(old/name)==h,'bound input',k,name)
            locks[f.name] = sha(f)
        if i in [1,2]:
            with (r/'pool.csv').open() as f:
                pool = list(csv.DictReader(f))
            ids = [sorted(x['qid'] for x in pool if x['model']==m) for m in MODELS]
            check(ids[0]==ids[1] and len(set(ids[0]))==30,'public identity')
            prefix = '' if i==1 else 'new1'
            files = read(old/('main.lock.json' if i==1 else 'new1.lock.json'))['files']
            check({p for p in files if p.endswith('.gz')}=={f'{prefix}{m}-{q}.gz' for m in MODELS for q in ids[0]},'archives')
        info[k] = dict(anchors=anchors,locks=locks,shards=shards)
    mapping = Path('.private/002/mapping.json')
    f = mapping.parent/'main.lock.json'
    check(sha(f)==hist['mapping_lock']==read(Path('reports/002/inputs.json'))['locks']['main']['sha256']
          and sha(mapping)==hist['mapping']==read(f)['files']['mapping.json'],'AIME mapping')
    info['002'] = dict(mapping=sha(mapping),lock=sha(f))
    return info


def guard(*stages):
    cfg = read(R/'protocol.json')
    check(sha(R/'protocol.json')==sha(P/'snapshot/protocol.json') and sha(P/'measure.py')==cfg['wrapper'],'freeze')
    for k,v in cfg['frozen'].items():
        check(sha(Path(k))==v==sha(P/'snapshot'/Path(k).name),'snapshot',k)
    check(history()==cfg['history'],'input digest')
    for stage in stages:
        lock = read(P/(stage+'.lock.json'))
        check(lock['protocol']==sha(R/'protocol.json'),'stage protocol')
        for k,v in lock['files'].items():
            check(sha(P/k)==v,'stage bytes',k)
    if stages:
        check('tests' in stages and read(P/'tests.json')['passed'],'synthetic gate')
    return cfg


def packed(ds,m,q):
    name = f'{m}-{q}.gz'
    return Path('.private/005')/name if ds=='AIME' else Path('.private/006')/('new1'+name)


def key(ds,m,q,t,reg):
    return dict(dataset=ds,model=m,regime=reg,qid=q,trial=t,block=(t-1)//500+1)


def filename(ds,m,reg,b,j):
    return f'{ds}-{m}-{reg}-b{b}-p{j}.csv'


def write_csv(f,rows):
    with f.open('x',encoding='utf8',newline='') as out:
        w = csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    check(f.stat().st_size<=2097152,'shard size',f)
