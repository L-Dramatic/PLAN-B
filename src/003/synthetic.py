"""Record the test gate without reading any prior trials."""
from store import P,R,read,save,sha,check,now,seal
import sys
from pathlib import Path
import unittest


cfg = read(R/'protocol.json')
check(sha(R/'protocol.json')==sha(P/'snapshot/protocol.json'),'frozen protocol')
for name,digest in cfg['hashes'].items():
    check(sha(Path(name))==digest,'freeze',name)
sys.path.insert(0,'tests/003')
import test_exact
start = now()
with (P/'tests.log').open('x',encoding='utf8') as f:
    result = unittest.TextTestRunner(stream=f,verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromModule(test_exact))
passed = result.wasSuccessful() and result.testsRun==3
save(P/'tests.json',dict(start=start,end=now(),passed=passed,tests=result.testsRun,seed=1,
                         hand=4,random_pairs=49,log=sha(P/'tests.log')))
seal('synthetic',[P/'tests.log',P/'tests.json'])
check(passed,'synthetic tests')
print('synthetic tests passed')
