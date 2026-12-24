"""File formats and locks only. Historical inputs are read-only."""
import csv, json, stat, hashlib
from pathlib import Path
from datetime import datetime, timezone, timedelta

D = Path('reports/006')
B = Path('.private/006')
P = Path('.private/007')
R = Path('reports/007')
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


BASE = 'dd995e5f060ff891e90ebcdabf9404aefcf50b64'
HISTORY = 'c9135554ddebf753971ca9c4fa050d6bb21744ad'


def history():
    import subprocess
    anchors = dict(zip(('protocol.json','inputs.json','checks.json'),(
        '93d3cdc3b78ed39bb956152a79e5bb4ce34ef609d85e7472ad282e8f009391f3',
        '0c89485f294bbda88a287fdd15a8651fc660751da02a19ee2d62749dedb7a768',
        '953ea855d4bc929313b75d7eb8378a99ead600b5c6a5e9f394ce6b44480907c1')))
    for k,v in anchors.items():
        blob = subprocess.check_output(['git','show',HISTORY+':reports/006/'+k])
        check(hashlib.sha256(blob).hexdigest()==sha(D/k)==v,'006 Git anchor',k)
    inputs,checks = read(D/'inputs.json'),read(D/'checks.json')
    shards = {}
    for r in inputs['shards']:
        k = r['file']
        if k=='pool.csv' or k.startswith('repeat/'):
            f = D/k
            check(k not in shards and sha(f)==checks['sha256'][k]==r['sha256']
                  and r['bytes']==f.stat().st_size and len(f.read_bytes().splitlines())-1==r['rows']
                  ==(60 if k=='pool.csv' else 5000),'006 shard',k)
            shards[k] = r['sha256']
    check(len(shards)==49 and checks['passed'] and inputs['protocol']==anchors['protocol.json'],'006 scope')
    with (D/'pool.csv').open() as f:
        groups = list(csv.DictReader(f))
    ids = {m:sorted(x['qid'] for x in groups if x['model']==m) for m in MODELS}
    check(ids['M14']==ids['G20'] and len(set(ids['M14']))==30,'shared ids')
    drop = []
    for key in ['cd1858','1bd0c2','308569']:
        pick = [q for q in ids['M14'] if q.startswith(key)]
        check(len(pick)==1,'prefix',key)
        drop += pick
    check([sum(int(x['Qstar']) for x in groups if x['model']==m) for m in MODELS]==[26,25],'Qstar')
    locks = {}
    for stage in ('fees','pool','new1','new2'):
        p = B/(stage+'.lock.json')
        check(sha(p)==inputs['locks'][p.name]['sha256'],'006 lock',stage)
        locks[p.name] = sha(p)
        lock = read(p)
        check(lock['protocol']==anchors['protocol.json'],'006 protocol',stage)
        for k,v in lock['files'].items():
            check(sha(B/k)==v,'006 locked bytes',k)
    paths = read(B/'new1.lock.json')['files']
    check({k for k in paths if k.endswith('.gz')}=={f'new1{m}-{q}.gz' for m in MODELS for q in ids[m]},'trajectories')
    return dict(commit=HISTORY,anchors=anchors,public=shards,locks=locks,drop=drop,
                private={k:sha(B/k) for k in ['admission.json','mapping.json','pool.json']},archives=60)


def guard(*stages):
    cfg = read(R/'protocol.json')
    check(sha(R/'protocol.json')==sha(P/'snapshot/protocol.json') and
          sha(P/'measure.py')==cfg['wrapper'],'frozen')
    for k,v in cfg['frozen'].items():
        check(sha(Path(k))==v==sha(P/'snapshot'/Path(k).name),'snapshot',k)
    check(cfg['history']==history(),'history')
    for stage in stages:
        record = read(P/(stage+'.lock.json'))
        check(record['protocol']==sha(R/'protocol.json'),'stage protocol')
        for k,v in record['files'].items():
            check(sha(P/k)==v,'stage',k)
    if stages:
        check('tests' in stages and read(P/'tests.json')['passed'],'synthetic gate')
    return cfg
