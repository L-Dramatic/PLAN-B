"""Pre-freeze tests on invented paths only."""
from store import *
import sys
from math import perm
from fractions import Fraction as F
from itertools import product
sys.path.insert(0,'tests/015')
from oracles import tick,draws,vertices
import events,heapcheck,blind,score,primal,dual,rebuild,matching,unordered


def example(xs,L):
    x = list(xs)+['No']*(32-len(xs))
    lengths = list(L)+[10]*(32-len(L))
    z = events.run(lambda i:(x[i],lengths[i]))
    assert z==heapcheck.full(x,lengths)
    assert all(z[k]==v for k,v in tick(x,lengths).items())
    assert z['C4']==4*z['V4']<=z['C32']
    return z


def schedules():
    lengths = [9,9,9,1,1,1,1]
    a = example('xyzabba',lengths)
    assert a['order'][:4]==[3,4,5,6] and a['state']==['0110',3] and a['a4']=='a'
    assert [v[0] for v in a['events'][:4]]==[1,2,3,4]
    assert a['paid']==[4,4,4,1,1,1,1] and a['C4']==16
    z = example('xxxyzyz',lengths)
    assert all(z[k]==a[k] for k in ('events','C4','C32','order')) and z['state'][1]==3
    z = example('uvcabba',[5,7,20,1,1,1,1,1])
    assert z['state']==a['state'] and z['events'][:4]==a['events'][:4] and z['C4']==16
    assert example('yyybaab',lengths)['state']==a['state']
    z = example(['No','ERR','','a'],[1]*4)
    assert z['state']==['0123',0] and z['C4']==4 and z['tie4'] and z['a4']=='No'
    z = example('abbaab',[1,1,2,2,1,1])
    assert z['crossing'] and z['arrived']==6 and z['C4']==8 and z['order'][:6]==list(range(6))
    assert z['state']==['0110',0] and z['a4']=='a'
    z = example('ab'*16,[0]*32)
    assert z['C4']==z['C32']==0 and z['V4']==0 and z['at']==1 and len(z['events'])==8
    assert z['tie32'] and z['a32']=='a' and z['events'][-1][1]==8
    z = example('ab'*16,[5,1,5,1,0,0,0,0])
    assert z['events'][1][:3]==[1,1,[4,5]] and z['a4']=='b' and z['a32']=='a'
    assert z['h0']=='0101'
    for g,kind in [('a','fix'),('b','harm'),(None,'wrong_switch')]:
        r,_ = score.attach(blind.flags(z),z,g)
        assert r[kind] and (g is not None or r['absent'] and not r['p0_num'])
    for h in rebuild.H:
        z = example(h,[0,0,0,0])
        assert z['state']==[h,0]
    for L in product((0,1,2),repeat=6):
        z = example('abbaab',L)
        assert z['state']==example('baabba',L)['state']


def references():
    trials = 0
    for tags in ['aaabb','aaabbbccde','abcde','aaaa']:
        for g in ('a','b',None):
            observed = draws(tags,g)
            assert sum(d for _,d in observed.values())==perm(len(tags),4)
            for h in rebuild.H:
                a,d = observed[h]
                assert matching.match(h,tags.count(g) if g else 0,
                    tuple(sorted(tags.count(v) for v in set(tags) if v!=g)))==(a,d)
                if d:
                    p,_ = matching.probability(tags,g,h)
                    q,_ = unordered.reference(tags,g,h)
                    assert p==q==F(a,d)
                    if g is None:
                        assert p==0
                    trials += 1
    assert matching.probability('aaabb','a','0011')[0]==F(1,2)
    assert matching.probability('aaabb','a','0001')[0]==1
    return trials


def linear():
    cases = [[(1,1),(1,-1)],[(2,1),(4,2)],[(0,1),(0,-1)],[(2,-1),(1,-1)],
             [(0,3),(3,-1),(4,1),(2,1)],[(1,1),(2,2),(3,0),(4,0),(5,3),(1,-1)],
             [(3,1),(3,1),(3,-1),(3,2)],[(1,0),(3,0)],[]]
    tested = 0
    for num,pairs in enumerate(cases):
        for sample,cost in ((1,1),(3,1),(1,3)):
            a = [(x*sample*cost,y*sample) for x,y in pairs]
            h = {i:(sum(x for x,y in a[i:i+2]),sum(y for x,y in a[i:i+2])) for i in range(0,len(a),2)}
            hu = dict(enumerate(a))
            one,b = primal.solve(h,hu)
            two,c = dual.solve(h,hu)
            assert [r[:3] for r in one]==two and b==c
            values = []
            for z in range(sum(x for x,y in a)+1):
                low,high = [vertices(list(t.values()),z) for t in (h,hu)]
                values.append(high-low)
                for t,v in [(h,low),(hu,high)]:
                    gain,paid,probs = primal.point(t,primal.blocks(t),z)
                    assert gain==v==dual.optimum(dual.lines(t.values())[0],z) and paid<=z
                tested += 1
            assert b==values.index(max(values))
            if num==0:
                assert b==sample*cost and 100*max(values)/(2*sample)==50
            if num==1:
                assert not any(values)
                assert primal.point(hu,primal.blocks(hu),1)[2]=={0:F(1,6*sample*cost),1:F(1,6*sample*cost)}
            if num in (2,3,7,8):
                assert b==0
    return tested


if __name__=='__main__':
    assert __debug__
    budget()
    hist = history()
    sources = [R/'TASK.md',*sorted(Path('src/015').glob('*.py')),*sorted(Path('tests/015').glob('*.py'))]
    frozen = {f.as_posix():sha(f) for f in sources}
    for f in sources[1:]:
        compile(f.read_bytes(),str(f),'exec')
    schedules()
    trials = references()
    prices = linear()
    assert all(sha(Path(k))==v for k,v in frozen.items())
    save(P/'tests.json',dict(passed=True,time=now(),history=hist,frozen=frozen,
         synthetic=dict(schedules=729,patterns=15,probabilities=trials,vertex_budgets=prices,lp_cases=27)))
    save(P/'tests.lock.json',dict(time=now(),files={'tests.json':sha(P/'tests.json')}))
    for f in (P/'tests.json',P/'tests.lock.json'):
        f.chmod(stat.S_IREAD)
    print(trials,prices,now())
