import sys
from store import *
sys.path.extend(['tests/010','tests/011'])
from test010 import run
from test011 import extra

if __name__=='__main__':
    assert __debug__
    prior = history()
    files = [R/'TASK.md']+sorted(Path('src/011').glob('*.py'))+[Path('tests/011/test011.py')]
    start = {p.as_posix():sha(p) for p in files}
    counts = run()
    more = extra()
    assert start=={p.as_posix():sha(p) for p in files}
    save(P/'tests.json',dict(time=now(),frozen=start,history=prior,extra=more,**counts))
    save(P/'tests.lock.json',dict(time=now(),files={'tests.json':sha(P/'tests.json')}))
    for f in ['tests.json','tests.lock.json']:
        (P/f).chmod(stat.S_IREAD)
    print(counts,more)
