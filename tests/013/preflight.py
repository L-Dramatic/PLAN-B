"""Pre-freeze synthetic verification of policy library, audit and LP."""
import sys,time
from itertools import product
from collections import Counter
from fractions import Fraction as F
sys.path.insert(0,'src/013')
import hull,mix,curves,planes,rebuild,synthetic,verify,primary
from store import *

if __name__=='__main__':
    start = time.perf_counter()
    assert __debug__
    files = {p.as_posix():sha(p) for d in ('src/013','tests/013') for p in sorted(Path(d).glob('*.py'))}
    assert mix.LIB==rebuild.LIB and mix.SETS['hard']==rebuild.HARD
    assert len(set(mix.LIB))==71 and len(rebuild.HARD)==11
    count = 0
    for x,y,a,b,c,cap in product(range(4),range(4),range(4),range(4),range(4),range(5)):
        values = {'G':(0,a),'F':(x,b),'Q':(y,c)}
        z = mix.solve('GFQ',values,cap)
        assert z==hull.optimum('GFQ',values,cap)
        count += 1
    collinear = dict(G=(0,8),F=(2,6),Q=(4,4),Q1=(4,4),D_F=(1,9))
    for cap in range(6):
        x = mix.solve(list(collinear),collinear,cap)
        assert x==hull.optimum(list(collinear),collinear,cap)
        assert x['Z']==max(4,8-cap)
        assert x['i']=={2:'F',4:'Q',5:'Q'}.get(cap,'G')
        assert x['j']=={1:'F',3:'Q'}.get(cap,'NA')
        count += 1
    for missing in range(5):
        sample = []
        for d in (1,2,2,3,4):
            if d==missing:
                continue
            row = {m:[i*d+j for j in range(9)] for i,m in enumerate(rebuild.PHYSICAL)}
            sample.append(dict(row,d=d))
        t = rebuild.totals(sample)
        for k in mix.TABLES:
            assert t[k]==list(map(sum,zip(*(r[mix.route(k,r['d'])] for r in sample))))
    clocks = planes.points(F(5,2))
    assert len(clocks)==8 and clocks==set(curves.vertices(F(5,2)))
    total = Counter()
    for x,d in [('a'*32,[100,20,20,20]+[2]*28),('abab'+'b'*28,[100,1,2,3]+[10]*28),
                ('abcd'*8,[0,1,0,1]*8),('ab'*16,[0]*32)]:
        meta,out = synthetic.branches(x,d)
        s,g = [primary.run(m,lambda i:(x[i],d[i])) for m in ('S0','G')]
        for name,a in out.items():
            verify.audit(name,a,s,g,meta,total)
    result = dict(mixture_cases=count,mappings=64,bucket_patterns=5,vertices=len(clocks),audit=total)
    print(result)
    save(P/'preflight.json',dict(time=now(),seconds=time.perf_counter()-start,files=files,result=result))
