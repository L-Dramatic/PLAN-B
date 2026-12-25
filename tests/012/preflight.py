"""Synthetic checks of the release path and visibility. Never read any real data."""
from pathlib import Path
import sys
sys.path.insert(0,'src/012')
import aggregate,primary,alternate,verify,schedule,simplex,rebuild,release
from store import *
from collections import Counter
from fractions import Fraction as F
from itertools import product
from curves import vertices
from planes import points


def synthetic():
    assert set(vertices(F(5,2)))==points(F(5,2))
    checked = 0
    for a,b,r in product(range(4),repeat=3):
        for zg,zf,zq in product([1,2],repeat=3):
            t = dict(G_X=0,F_X=a,Q_X=b,R_X=r,G_Z=zg,F_Z=zf,Q_Z=zq,R_Z=1)
            first = aggregate.mix(t)
            vs,win,simple = simplex.optimize(t)
            assert {v['point']:[v[k] for k in ('pG','pF','pQ','Z','X','slack')] for v in vs}==first['points']
            assert (win['point'],simple['point'])==(first['best'],first['simple'])
            checked += 1
    paths = 0
    for x,d in [('a'*32,[100,20,20,20]+[100]*28),('baaab'+'a'*27,[100,20,20,20,100,20,20,150]+[100]*24),
                ('b'+'a'*31,[100,20,20,20,100,20,20]+[100]*25),('ab'*16,[20,1,3,25]*8)]:
        def draw(i):
            return x[i],d[i]
        rs = {m:primary.run(m,draw) for m in MODES}
        schedule.validate(rs)
        for m,a in rs.items():
            b,segments = alternate.run(m,draw)
            assert a==b
            verify.measure(m,b,rs['S0'],rs['G'],segments,Counter())
            clone = primary.run(m,lambda i:(int(x[i]=='b'),d[i]))
            assert a['events']==clone['events']
            hidden = primary.run(m,lambda i:('new' if i>=4 else x[i],d[i] if i<4 else 300))
            assert a['events'][:2]==hidden['events'][:2]
            paths += 1
    return dict(mixture_cases=checked,event_cases=paths,vertices=len(points(F(5,2))))


if __name__=='__main__':
    assert __debug__
    sources = sorted(Path('src/012').glob('*.py'))+sorted(Path('tests/012').glob('*.py'))
    digests = {p.as_posix():sha(p) for p in sources}
    for f in sources:
        compile(f.read_bytes(),str(f),'exec')
    result = synthetic()
    save(P/'preflight.json',dict(time=now(),files=digests,result=result))
    print(result)
