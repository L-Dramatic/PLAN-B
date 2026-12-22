"""File, evidence and integrity operations. No shared statistical code."""
from pathlib import Path
import csv, json, stat, zipfile
from datetime import datetime, timezone, timedelta
from hashlib import sha256

P = Path('.private/004')
R = Path('reports/004')
Z = Path('.private/001/prefix-consistency-data.zip')
B = Path('.private/002')
MODELS = ('M14','G20')


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def sha(path):
    with path.open('rb') as f:
        h = sha256()
        for part in iter(lambda:f.read(1048576), b''):
            h.update(part)
        return h.hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, obj):
    with path.open('x',encoding='utf8',newline='\n') as f:
        json.dump(obj,f,ensure_ascii=False,default=str,allow_nan=False,indent=2)
        f.write('\n')


def require(test, name, *context):
    if not test:
        path = P/'first_failure.json'
        if not path.exists():
            save(path,[now(),name,context])
        raise ValueError(name)


def seal(stage, files):
    dest = P/(stage+'.lock.json')
    save(dest,dict(time=now(),protocol=sha(R/'protocol.json'),
                   files={f.relative_to(P).as_posix():sha(f) for f in files}))
    for f in [*files,dest]:
        f.chmod(stat.S_IREAD)


def guard(*stages):
    p = R/'protocol.json'
    cfg = read(p)
    require(sha(p)==sha(P/'snapshot/protocol.json'),'protocol')
    for name,digest in cfg['frozen'].items():
        require(sha(Path(name))==digest,'frozen bytes',name)
    require(sha(Z)==cfg['zip'] and Z.stat().st_size==74934915,'ZIP')
    f = B/'main.lock.json'
    require(sha(f)==read(Path('reports/002/inputs.json'))['locks']['main']['sha256']
            ==cfg['mapping_lock'],'002 lock')
    require(sha(B/'mapping.json')==read(f)['files']['mapping.json'],'mapping')
    for stage in stages:
        lock = read(P/(stage+'.lock.json'))
        require(lock['protocol']==sha(p),'stage protocol',stage)
        for k,v in lock['files'].items():
            require(sha(P/k)==v,'sealed output',stage,k)
    return cfg


def raw(model):
    with zipfile.ZipFile(Z) as z:
        for item in read(P/'members.json')[model]:
            b = z.read(item['name'])
            require(sha256(b).hexdigest()==item['sha256'],'member',model)
            yield b


def history():
    with open('reports/003/pool.csv',encoding='utf8') as f:
        return {r['qid']:[int(r[k]) for k in ['n','agree','cg','dg']] for r in csv.DictReader(f)}


def bind():
    cfg = guard('tests')
    require(read(P/'tests.json')['passed'],'test gate')
    members = {}
    with zipfile.ZipFile(Z) as z:
        items = z.infolist()
        require(len(items)==len({i.filename.casefold() for i in items})==131
                and sum(i.file_size for i in items)==472354608 and all(
                not i.flag_bits and not stat.S_ISLNK(i.external_attr>>16)
                and not Path(i.filename).is_absolute() and not any(x in i.filename
                for x in ('..',':',chr(92))) for i in items),'directory')
        for m,entries in cfg['members'].items():
            members[m] = []
            for ref in entries:
                b = z.read(ref['name'])
                require(len(b)==ref['bytes'] and z.getinfo(ref['name']).CRC==ref['crc32'],'size')
                members[m].append(dict(**ref,sha256=sha256(b).hexdigest()))
    old = read(Path('reports/002/inputs.json'))['audit']
    require([d['sha256'] for d in members['G20']]==[old['source'],old['x3_sha256']],'G20 version')
    save(P/'members.json',members)
    seal('members',[P/'members.json'])


if __name__=='__main__':
    bind()
