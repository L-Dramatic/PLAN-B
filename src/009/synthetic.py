import sys
from store import *

if __name__=='__main__':
    guard()
    sys.path.insert(0,'tests/009')
    from test009 import suite
    cases = list(suite())
    check(len(cases)==7,'synthetic')
    save(P/'tests.json',dict(passed=True,time=now(),cases=cases))
    seal('tests',[P/'tests.json'])
    print(cases)
