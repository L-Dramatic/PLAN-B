"""Pre-input tests, with synthetic copies only."""
import numpy as np
from collections import Counter
from fractions import Fraction as F
from scipy.stats import beta
import primary as a
import alternate as b
from score import classify,scored


def suite():
    assert len(set(a.STATES))==22
    for seed,first,second in [(0,[40,24,86,51,8,108,127,96],[76,43,15,93,95,45,3,100]),
                              (99,[91,15,84,100,112,6,114,25],[28,7,3,90,98,42,37,119])]:
        rng = np.random.RandomState(seed)
        arr = np.arange(128)
        rng.shuffle(arr)
        assert list(arr[:8])==first and list(arr[32:40])==second
        assert len(set(arr))==128 and not set(arr[:32]).intersection(arr[32:64])
        if seed==0:
            arr = np.arange(128)
            rng.shuffle(arr)
            assert list(arr[:8])==[89,108,74,109,71,126,104,48]
    yield 'shuffle vectors and disjoint halves'
    for x in range(1,33):
        for y in range(min(32-x,x)+1):
            if x+y<2:
                continue
            p = a.confidence(x,y)
            oracle = 1-beta.cdf(.5,x+1,y+1)
            assert p==b.tail(x,y) and abs(float(p)-oracle)<1e-10 and (p>F(19,20))==(oracle>.95)
    assert a.confidence(4,0)==F(31,32)
    yield 'ASC strict threshold, all feasible counts, SciPy'
    def replay(seq):
        fees = list(range(32))
        h,z = a.baseline(seq,fees)
        assert b.evaluate(seq,fees)==(z,h)
        return z
    assert a.winner([9,0]*4)==9 and a.winner([0,9]*4)==0
    assert replay(['No']*32)['ASC']==['No',4,6]
    assert replay(['']*32)['ESC']==['',5,10]
    z = replay(list(range(32)))
    assert all(v[0]==0 for v in z.values()) and z['ASC'][1]==z['ESC'][1]==32
    seq = [8,2,8,1,8]*6+[3,3]
    z = replay(seq)
    assert z['ESC']==[3,32,496] and z['32'][0]==8
    assert replay([9,0]*16)['14'][0]==9
    yield 'fixed prefixes, first occurrence vs ID, unanimity, distinct, No, empty, ESC last window'
    x,y = replay(['a']*8+['b']*24),replay(['a']*32)
    proxy = a.proxy(x,y)
    assert (proxy['dS'],proxy['dD'])==(1,-1) and a.proxy(y,x)['dD']==0
    r = dict(qid='test',fold=0,seed=0,side='A',predictions=x,**proxy)
    for g,d,kind in [('a',-1,'harm'),('b',1,'fix'),('c',0,'wrong_switch')]:
        z = scored(r,g)
        assert z['kind']==kind and z['dg']==d and F(z['gnet'])==2*d-F(9,50)
    assert classify(0,1,1)=='same_right' and classify(0,0,0)=='same_wrong'
    yield 'swapped proxy, absent label, negative D, rewards, change decomposition'
    for n in (39,40):
        for scores in [[1]*n,[F(1)]*7+[F(1,2)]*3+[F(3,6)]*3+[0]*(n-13)]:
            ps,edge = a.quota(scores)
            bs,_,size,take = b.direct([-v for v in scores])
            assert ps==bs and sum(ps)==F(n,4) and edge[1:]==(size,take)
            if len(set(scores))==1:
                assert set(ps)=={F(1,4)}
            else:
                assert ps[7:13]==[F(n-28,24)]*6
    yield 'reduced equality, boundary six with three slots, all ties and fractional deletion quota'
    source = [dict(qid=str(f),fold=f,h='8',dS=int(f>1),dD=-int(f>1)) for f in range(5)]
    model = a.fit(a.prepare(source),0)
    assert model['8']['rows']==4 and model['8']['questions']==4
    assert model['4.4']['fallback']==1 and model['4.4']['D']==F(-3,4)
    assert model==b.fitted(b.prep(source),0,None,a.STATES)
    held = [dict(qid='0',fold=0,h='4.4',dS=1,dD=1)]*200
    assert a.fit(a.prepare(source+held),0)==model
    tied = a.actions(['8']*40,model)
    assert all(x['pD']==x['pS']==x['pR']==F(1,4) for x in tied)
    assert sum((x['pD']-x['pS'])*(-1)**i for i,x in enumerate(tied))==0
    yield 'held fold, support and fallback, constant assignments and zero contrast'
    for i,(s,d) in enumerate([(0,0),(1,-1),(1,1)]):
        source.append(dict(qid='1',fold=1,h=['4.4','5.3','6.2'][i],dS=s,dD=d))
    frozen = a.fit(a.prepare(source),0)
    def copy(changed,rename):
        hs,truth = [],[]
        for i in range(40):
            count = i%5+4
            prefix = [0]*count+[1]*(8-count)
            seq = prefix+[2 if changed else 0]*24
            other = [1 if changed else 3]*32
            fees = [2]*8+[1000 if changed else 1]*24
            g = (i+int(changed))%4
            if rename:
                seq,other,g = [9-x for x in seq],[9-x for x in other],9-g
            h,x = a.baseline(seq,fees)
            _,y = a.baseline(other,fees)
            hs.append(h)
            truth.append((a.proxy(x,y),int(x['32'][0]==g)-int(x['8'][0]==g)))
        act = a.actions(hs,frozen)
        return act,truth,sum((x['pD']-x['pS'])*v[1] for x,v in zip(act,truth))
    before = copy(False,False)
    assert before[0]==copy(True,False)[0] and before==copy(False,True)
    yield 'held labels, future votes and fees, other half, anonymous relabel invariance'
