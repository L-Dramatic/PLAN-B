from store import *
import sys

if __name__=='__main__':
    guard()
    sys.path.insert(0,'tests/010')
    from test010 import run
    summary = run()
    save(P/'tests.json',dict(time=now(),**summary))
    seal('tests',[P/'tests.json'])
    print(summary)
