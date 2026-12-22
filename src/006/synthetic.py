import sys,unittest
from store import P,guard,save,seal,now,check
guard()
sys.path.insert(0,'tests/006')
import test006
start = now()
with (P/'tests.log').open('x',encoding='utf8') as f:
    result = unittest.TextTestRunner(stream=f,verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromModule(test006))
passed = result.wasSuccessful() and result.testsRun==5
save(P/'tests.json',dict(start=start,end=now(),passed=passed,tests=result.testsRun))
seal('tests',[P/'tests.json',P/'tests.log'])
check(passed,'synthetic')
