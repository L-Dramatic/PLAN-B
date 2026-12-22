"""只共享文件、摘要和版本管理，不共享数值运算。"""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from hashlib import sha256
import csv
import json
import stat
import zipfile

P = Path('.private/003')
B = Path('.private/002')
R = Path('reports/003')
D = Path('reports/002')
Z = Path('.private/001/prefix-consistency-data.zip')
BASE = 'data-self-judge/gpt-oss-20b_aime2025_jsonl/'


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def save(p,obj):
    with p.open('x',encoding='utf8',newline='\n') as f:
        json.dump(obj,f,default=str,ensure_ascii=False,indent=2,allow_nan=False)
        f.write('\n')


def table(p,rows):
    with p.open('x',encoding='utf8',newline='') as f:
        out = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


def check(ok,code,*details):
    if not ok:
        f = P/'first_failure.json'
        if not f.exists():
            save(f,[code,details])
        raise ValueError(code)


def seal(name,files):
    f = P/(name+'.lock.json')
    save(f,dict(time=now(),protocol=sha(R/'protocol.json'),files={x.name:sha(x) for x in files}))
    for x in files+[f]:
        x.chmod(stat.S_IREAD)


def guard(previous=None):
    cfg = read(R/'protocol.json')
    check(sha(R/'protocol.json')==sha(P/'snapshot/protocol.json'),'protocol')
    for k,h in cfg['hashes'].items():
        check(sha(Path(k))==h,'frozen bytes',k)
    for k,h in cfg['generation'].items():
        check(sha(P/k)==h,'generation source')
    for name,entry in read(D/'inputs.json')['locks'].items():
        f = B/(name+'.lock.json')
        check(sha(f)==entry['sha256']==cfg['locks'][name],'history lock')
        for k,h in read(f)['files'].items():
            check(sha(B/k)==h,'history files')
    check(read(P/'tests.json')['passed'],'tests')
    if previous:
        f = read(P/(previous+'.lock.json'))
        check(f['protocol']==sha(R/'protocol.json'),'stage protocol')
        for k,h in f['files'].items():
            check(sha(P/k)==h,'previous stage')
    return cfg


def raw_members():
    cfg = read(R/'protocol.json')
    check(Z.stat().st_size==74934915 and sha(Z)==cfg['zip'],'zip')
    with zipfile.ZipFile(Z) as z:
        items = z.infolist()
        check(len(items)==len({i.filename.casefold() for i in items})==131 and
              sum(i.file_size for i in items)==472354608 and all(
              not i.flag_bits and not stat.S_ISLNK(i.external_attr>>16) and
              not Path(i.filename).is_absolute() and not any(v in i.filename for v in
              ['..',':','\\']) for i in items),'zip safety')
        init = z.read(BASE+'_init.jsonl')
        regen = z.read(BASE+'_rm25pct_full_x3.jsonl')
    old = read(D/'inputs.json')['audit']
    check(sha256(init).hexdigest()==old['source'] and sha256(regen).hexdigest()==old['x3_sha256'],
          'member hash')
    return init,regen
