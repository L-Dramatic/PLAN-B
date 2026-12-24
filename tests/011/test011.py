from fractions import Fraction as F
from collections import Counter
from test010 import run_pair,exact
from curves import EX,dot,vertices,worst,differences,RATES
from planes import points,solve


def rational(mode,x,lengths,f):
    # Recompute all decisions on a clock with remaining service per active job.
    clock = F(0)
    waiting,known = {},{}
    issued = used = 0
    events = []
    while True:
        arrivals = []
        if waiting:
            step = min(waiting.values())*f[len(waiting)-1]
            clock += step
            speed = 1/f[len(waiting)-1]
            for j in sorted(list(waiting)):
                waiting[j] -= speed*step
                if not waiting[j]:
                    arrivals.append(j+1)
                    known[j] = x[j]
                    del waiting[j]
        def stop(values,u):
            a,b = (sorted(Counter(values).values(),reverse=True)+[0,0])[:2]
            return len(values)+u>=2 and exact(a+u,b)>F(19,20)
        end = False
        while used in known:
            used += 1
            if used==len(x) or stop(x[:used],0):
                end = True
                break
        if not end:
            while issued<len(x) and len(waiting)<(1 if mode=='S0' else 4):
                visible = known.values() if mode=='G' else x[:used]
                if mode!='S0' and stop(visible,issued-len(visible)):
                    break
                waiting[issued] = F(lengths[issued])
                issued += 1
        events.append((arrivals,issued,used))
        if end:
            assert not waiting
            return clock,events
        assert waiting


def extra():
    checks = 0
    for r in RATES:
        assert points(r)==set(vertices(r))
    assert len(points(1))==8 and len(points(4))==1
    for i,(x,d) in enumerate([
            (['No']*32,[8,1,2,3]+[1]*28),
            (list('abab'+'b'*28),[10]+[1]*31),
            (list('abab'+'b'*28),[10,1,1,1,5,6,7,20,1,1]+[1]*22),
            (['','ERR','No',0]*8,[0,1,1,0]*8),
            (['','ERR']*16,[0]*32)]):
        runs = run_pair(x,d)
        for m in ('S0','P','G'):
            a = runs[m]
            assert sum(a['tau'])==a['T'] and dot(a['tau'],range(1,5))==a['W']
            for f in [EX,*vertices(1)]:
                t,order = rational(m,x,d,f)
                assert t==dot(a['tau'],f)
                assert order==[([j for j,_ in e[1]],e[9].bit_length(),e[5]) for e in a['events']]
                checks += 1
        p,g = [runs[m]['tau'] for m in 'PG']
        D,z,loss = differences(p,g)
        for r in RATES:
            assert solve(p,g,r)==worst(p,g,r)
        if i==0:
            assert p==g==[5,1,1,1] and runs['S0']['W']==14
        if i==1:
            assert sum(p)==12 and sum(g)==11 and runs['S0']['W']==19
        if i==2:
            assert runs['S0']['n']==10 and runs['S0']['W']==53
            assert p==[22,0,1,7] and g==[21,1,2,6] and z==-7 and min(D)<0
    return dict(clock_checks=checks,vertices=[len(points(r)) for r in RATES],case_delta30=-7)
