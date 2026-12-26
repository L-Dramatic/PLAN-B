"""Seal anonymous tables only. Never copy private labels or event logs."""
import shutil
from store import *


if __name__=='__main__':
    guard('rebuild')
    info = read(P/'comparison.json')
    files = [P/'repeat'/(name+'.csv') for _,_,name in chunks()]+[P/(k+'.csv') for k in info['tables']]
    assert len(files)==27
    seal('release',files)
    for f in files:
        dest = R/f.relative_to(P)
        dest.parent.mkdir(exist_ok=True)
        assert not dest.exists()
        shutil.copyfile(f,dest)
        assert sha(dest)==sha(f)
    print('Release',len(files),now())
