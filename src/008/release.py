import shutil
from store import *
from rebuild import build,encode
from audit import audit

if __name__=='__main__':
    assert __debug__
    guard('tests','source','confirmed','pilots','main','verify')
    tables = build(OUT)
    anchors = audit(tables)
    save(P/'audit.json',dict(anchors=anchors,verdict=tables['decision'],at=now()))
    for name,rows in tables.items():
        p = OUT/(name+'.csv')
        with p.open('xb') as f:
            f.write(encode(rows))
        check(p.stat().st_size<=2097152,'summary file',p)
    files = sorted(p for p in OUT.rglob('*') if p.is_file())
    seal('release',files+[P/'audit.json',P/'verify.lock.json'])
    for p in files:
        dst = R/p.relative_to(OUT)
        dst.parent.mkdir(exist_ok=True)
        check(not dst.exists(),'no overwrites')
        shutil.copyfile(p,dst)
        check(sha(p)==sha(dst),'release bytes')
    print('Verified release',now(),tables['decision'])
