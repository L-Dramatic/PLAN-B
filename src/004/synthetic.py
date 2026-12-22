import sys,unittest
from storage import guard,P,save,seal,now,require
guard()
sys.path.insert(0,'tests/004')
import test_budget
begin = now()
with (P/'tests.log').open('x',encoding='utf8') as file:
    result = unittest.TextTestRunner(stream=file,verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromModule(test_budget))
ok = result.wasSuccessful() and result.testsRun==5
save(P/'tests.json',dict(start=begin,end=now(),passed=ok,tests=result.testsRun))
seal('tests',[P/'tests.json',P/'tests.log'])
require(ok,'synthetic gate')
