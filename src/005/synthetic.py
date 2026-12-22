import sys,unittest
from store import P,guard,save,seal,now,check
guard()
sys.path.insert(0,'tests/005')
import test_votes
start = now()
with (P/'tests.log').open('x',encoding='utf8') as f:
    result = unittest.TextTestRunner(stream=f,verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromModule(test_votes))
passed = result.wasSuccessful() and result.testsRun==4
save(P/'tests.json',dict(start=start,end=now(),passed=passed,tests=result.testsRun))
seal('tests',[P/'tests.json',P/'tests.log'])
check(passed,'synthetic')
