"""File formats and locks only. Historical inputs are read-only."""
import csv, json, stat, hashlib
from pathlib import Path
from datetime import datetime, timezone, timedelta

D = Path('reports/004')
B = Path('.private/004')
P = Path('.private/005')
R = Path('reports/005')
Z = Path('.private/001/prefix-consistency-data.zip')
MAP = Path('.private/002/mapping.json')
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


def history():
    anchors = {'protocol.json':'64ad9ec2efcbbc734c1003565e7272dec7fac3ae289f1eefaac432f36cb27b9b',
               'inputs.json':'9cd35a868f6337cf6784e8d232599bfe7c11b414673496a2e05804c8c8ad4d3f',
               'checks.json':'dec1a8a5e2a11ff6bc689fb3ed27cecb00ca60d8ba8d0eec7ac86139ad7055d9'}
    for k,v in anchors.items():
        check(sha(D/k)==v,'anchor',k)
    proto,inputs,checks = [read(D/k) for k in anchors]
    for k,v in checks['sha256'].items():
        check(sha(D/k)==v,'004 hash',k)
    for ref in inputs['shards']:
        f = D/ref['file']
        check(sha(f)==ref['sha256'] and f.stat().st_size==ref['bytes'] and
              len(f.read_bytes().splitlines())==ref['rows']+1,'004 shard',f.name)
    snap = B/'snapshot'
    check(sha(snap/'protocol.json')==anchors['protocol.json'] and
          sha(snap/'measure.py')==proto['wrapper'],'004 snapshot')
    for k,v in proto['frozen'].items():
        check(sha(Path(k))==v,'004 frozen',k)
        if '/004/' in k:
            check(sha(snap/Path(k).name)==v,'004 snapshot',k)
    locks = {}
    for stage,entry in inputs['locks'].items():
        f = B/stage
        check(sha(f)==entry['sha256'],'004 lock',stage)
        lock = read(f)
        check(lock['protocol']==anchors['protocol.json'],'004 lock protocol',stage)
        for k,v in lock['files'].items():
            check(sha(B/k)==v,'004 locked bytes',k)
        locks[stage] = len(lock['files'])
    f = MAP.parent/'main.lock.json'
    check(sha(f)==read(Path('reports/002/inputs.json'))['locks']['main']['sha256']
          ==proto['mapping_lock'] and sha(MAP)==read(f)['files']['mapping.json'],'mapping')
    check(Z.stat().st_size==74934915 and sha(Z)==inputs['zip']['sha256']==
          '7d1002a6d53cfa236451acddc12f62b55eeb1f7e3cab33c5c2b3e2625844c5f9','zip')
    return dict(anchors=anchors,verified_shards=len(inputs['shards']),hashes=len(checks['sha256']),
                locked_counts=locks,locks=inputs['locks'],mapping_lock=sha(f),mapping=sha(MAP),
                zip=inputs['zip'],members=inputs['member_binding'])


def guard(*stages):
    cfg = read(R/'protocol.json')
    check(sha(R/'protocol.json')==sha(P/'snapshot/protocol.json'),'protocol')
    for k,h in cfg['frozen'].items():
        check(sha(Path(k))==h==sha(P/'snapshot'/Path(k).name),'snapshot',k)
    check(history()==cfg['history'],'historical binding')
    for stage in stages:
        lock = read(P/(stage+'.lock.json'))
        check(lock['protocol']==sha(R/'protocol.json'),'stage protocol')
        for k,v in lock['files'].items():
            check(sha(P/k)==v,'stage bytes',stage,k)
    if 'tests' in stages:
        check(read(P/'tests.json')['passed'],'test gate')
    return cfg


def public004(model,part):
    data = {}
    for b in range(1,5):
        with (D/'repeat'/f'{model}-b{b}-p{part}.csv').open(encoding='utf8') as f:
            for r in csv.DictReader(f):
                i = r['qid'],int(r['trial'])
                check(i not in data and r['model']==model and int(r['block'])==b==(i[1]-1)//500+1,'004 key')
                data[i] = {k:v for k,v in r.items() if k.startswith(('I_','G_','P_','L_'))
                           or k in ('IP_flip','IP_set','PL_flip','PL_set','IL_flip','IL_set','agree','dg')}
    check(len(data)==20000,'004 key count')
    return data
