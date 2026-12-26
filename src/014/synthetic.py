"""Pre-freeze theory challenge. Only synthetic paths."""
import random,sys
from collections import Counter
from itertools import product
sys.path.insert(0,'tests/014')
import ticks,online,offline
from audit import audit
from store import *


def compare(x,L,search=None,refs=False):
    z = online.run(lambda i:(x[i],L[i]),len(x))
    o = offline.solve(x,L)
    q = offline.solve(x,L,True)
    audit(z,o,q,x,L)
    a = ticks.run(x,L)
    for k in ('n','V','X','confirm','tau','winner'):
        assert a[k]==z[k],k
    assert a['ends']==o['ends']
    if search is not None:
        assert ticks.search(x,L,search)==z['V']
    if refs:
        g,r,base = [ticks.run(x,L,k) for k in ('G','R','Q1')]
        assert q['ends']==base['ends'] and q['X']==base['X']
        for j in range(o['n']):
            assert base['ends'][j]<=o['ends'][j]<=r['ends'][j]<=g['ends'][j]
        return z,r,base
    return z


def special(stats):
    for last,expected in [(100,8),(2,2)]:
        L = [100,20,20,20,last]
        z,r,q = compare('aaaaa',L,stats,True)
        assert z['n']==4 and z['W']==160 and z['V']==r['V']==q['V']==100
        assert [r['X'],z['X'],q['X']]==[min(4,last),expected,min(last,80)]
    z = compare('aaaaaa',[100,20,20,20,2,1])
    assert len(z['starts'])==5 and z['ends'][4]<100
    z,r,q = compare('aaaaa',[11,3,3,3,12],stats,True)
    assert z['X']==1 and z['starts'][4]==10 and z['V']==11 and not r['X']
    z,r,q = compare('baaaabb',[100,20,20,20,100,20,20],stats,True)
    assert [r['V'],z['V'],q['V']]==[196,192,120] and not (r['X'] or z['X'] or q['X'])
    assert z['starts'][4]<z['confirm'][4]
    tags = ['ERR','No','','a']*8
    z = compare(tags,[3]*32)
    assert z['winner']=='ERR' and z['n']==32 and len(z['intervals'][0][-1])==4
    h = compare('aaaaaa',[100,20,20,20,2,1])
    other = compare('zaaabc',[120,20,20,20,2,3])
    # Up to and including the step before the hidden first slot returns.
    assert h['intervals'][:2]==other['intervals'][:2]
    assert h['starts']==other['starts'][:5]
    assert h['intervals']==compare('aaaabc',[100,20,20,20,2,7])['intervals']
    assert z['intervals']==compare([1,3,4,2]*8,[3]*32)['intervals']
    for bad in (0,-1):
        L = [bad,1,1,1]
        for fn in (lambda:online.run(lambda i:('a',L[i]),4),lambda:offline.solve('aaaa',L),lambda:ticks.run('aaaa',L)):
            try:
                fn()
            except ValueError:
                continue
            raise AssertionError('did not reject length')


if __name__=='__main__':
    assert __debug__
    budget()
    sources = [Path('src/014')/(s+'.py') for s in ('store','online','offline','synthetic','audit')]+[Path('tests/014/ticks.py')]
    tested = {s.as_posix():sha(s) for s in sources}
    stats,examples = Counter(),Counter()
    special(examples)
    print('directed',examples,now(),flush=True)
    cases = Counter()
    for n,long in ((6,5),(8,20)):
        for i,x in enumerate(product('ab',repeat=n)):
            if i%32==0:
                budget()
            for L in product((1,long),repeat=n):
                try:
                    compare(x,L,stats if n==6 else None)
                except Exception:
                    save(P/'binary-failure.json',[x,L])
                    raise
                cases[str(n)] += 1
        print('binary',n,cases,stats,now(),flush=True)
    stream = random.Random(20261226)
    for i in range(1000):
        m = stream.randint(4,32)
        x = stream.choices('abc',weights=(6,2,1),k=m)
        L = [stream.randint(1,60) for _ in range(m)]
        try:
            z,r,q = compare(x,L,refs=True)
        except Exception:
            save(P/'random-failure.json',[i,x,L])
            raise
        cases['random'] += 1
        cases['simultaneous'] += any(len(a[-1])>1 for a in z['intervals'])
        cases['early_finish'] += any(v<u for v,u in zip(z['ends'],z['confirm']))
        cases['promote_then_speculate'] += sum(v<u for v,u in zip(z['starts'],z['confirm']))>=2
        cases['cap32'] += z['n']==32
    assert cases['6']==4096 and cases['8']==65536 and cases['random']==1000
    assert cases['promote_then_speculate'] and cases['early_finish']
    assert all(sha(Path(k))==v for k,v in tested.items())
    save(P/'synthetic.json',dict(time=now(),cases=cases,binary_tree=stats,directed_tree=examples,tested=tested))
    print(cases,now())
