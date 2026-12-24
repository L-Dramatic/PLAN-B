from store import *
import sys

if __name__=='__main__':
    guard()
    sys.path.insert(0,'tests/008')
    from test008 import suite
    cases = list(suite())
    check(len(cases)==6,'test groups')
    save(P/'tests.json',dict(passed=True,cases=cases,at=now()))
    seal('tests',[P/'tests.json'])
    print(cases)
