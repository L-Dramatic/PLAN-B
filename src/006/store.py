"""File formats and locks only. Historical inputs are read-only."""
import csv, json, stat, hashlib
from pathlib import Path
from datetime import datetime, timezone, timedelta

D = Path('reports/005')
B = Path('.private/005')
P = Path('.private/006')
R = Path('reports/006')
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
    import subprocess
    anchors = dict(zip(['protocol.json','inputs.json','checks.json'],[
        'ef22d1fd53aaea2c397780890529258b706990f78216f3448c12f1f309e90a32',
        '17251525b68b34bf1a8131ff218047b512503b437cebfc8de621f7b58ccd1c34',
        '5734635a05057c3d7a547356484c39dc7ee16ee36acaf4dbf4b8ce5a8b012364']))
    for k,v in anchors.items():
        check(hashlib.sha256(subprocess.check_output(['git','show','HEAD:reports/005/'+k])).hexdigest()==v,'Git anchor')
        check(sha(D/k)==v,'anchor',k)
    proto,inputs,checks = [read(D/k) for k in anchors]
    for k,v in checks['sha256'].items():
        check(sha(D/k)==v,'005 hash',k)
    for ref in inputs['shards']:
        f = D/ref['file']
        check(sha(f)==ref['sha256'] and f.stat().st_size==ref['bytes'] and
              len(f.read_bytes().splitlines())==ref['rows']+1,'005 shard',f.name)
    snap = B/'snapshot'
    check(sha(snap/'protocol.json')==anchors['protocol.json'] and
          sha(snap/'measure.py')==proto['wrapper'],'005 snapshot')
    for k,v in proto['frozen'].items():
        check(sha(Path(k))==v,'005 frozen',k)
        if '/005/' in k:
            check(sha(snap/Path(k).name)==v,'005 snapshot',k)
    locks = {}
    for stage,entry in inputs['locks'].items():
        f = B/stage
        check(sha(f)==entry['sha256'],'005 lock',stage)
        lock = read(f)
        check(lock['protocol']==anchors['protocol.json'],'005 lock protocol',stage)
        for k,v in lock['files'].items():
            check(sha(B/k)==v,'005 locked bytes',k)
        locks[stage] = len(lock['files'])
    h = inputs['history']
    a = Path('.private/004/admission.lock.json')
    check(sha(a)==h['locks'][a.name]['sha256']==read(Path('reports/004/inputs.json'))['locks'][a.name]['sha256']
          and read(a)['protocol']==h['anchors']['protocol.json']
          and sha(a.with_name('admission.json'))==read(a)['files']['admission.json'],'004 admission')
    f = MAP.parent/'main.lock.json'
    check(sha(f)==read(Path('reports/002/inputs.json'))['locks']['main']['sha256']
          ==h['mapping_lock'] and sha(MAP)==h['mapping']==read(f)['files']['mapping.json'],'mapping')
    check(Z.stat().st_size==74934915 and sha(Z)==h['zip']['sha256']==
          '7d1002a6d53cfa236451acddc12f62b55eeb1f7e3cab33c5c2b3e2625844c5f9','zip')
    return dict(anchors=anchors,verified_shards=len(inputs['shards']),hashes=len(checks['sha256']),
                locked_counts=locks,locks=inputs['locks'],mapping_lock=sha(f),mapping=sha(MAP),
                zip=h['zip'],admission_lock=sha(a))


def guard(*stages):
    cfg = read(R/'protocol.json')
    check(sha(R/'protocol.json')==sha(P/'snapshot/protocol.json'),'protocol')
    for k,h in cfg['frozen'].items():
        check(sha(Path(k))==h==sha(P/'snapshot'/Path(k).name),'snapshot',k)
    check(sha(P/'measure.py')==cfg['wrapper'],'wrapper')
    check(history()==cfg['history'],'historical binding')
    for stage in stages:
        lock = read(P/(stage+'.lock.json'))
        check(lock['protocol']==sha(R/'protocol.json'),'stage protocol')
        for k,v in lock['files'].items():
            check(sha(P/k)==v,'stage bytes',stage,k)
    if 'tests' in stages:
        check(read(P/'tests.json')['passed'],'test gate')
    return cfg
