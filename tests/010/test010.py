"""Synthetic counterexample search, no access to real rows."""
from itertools import product
from math import comb
from fractions import Fraction as F
from collections import Counter
import heap_engine as H
import scan_engine as L
from store import check,MODES


def exact(a,b):
    n = a+b+1
    return F(sum(comb(n,j) for j in range(a+1)),2**n)


def reference(xs):
    for n in range(1,len(xs)+1):
        v = xs[:n]
        a,b = sorted(Counter(v).values(),reverse=True)[:2] if len(set(v))>1 else (n,0)
        if n==len(xs) or (n>1 and exact(a,b)>F(19,20)):
            return n,max(v,key=v.count)


def run_pair(xs,d):
    def get(i):
        return xs[i],d[i]
    n,w = reference(xs)
    work = sum(d[:n])
    runs = {}
    for mode in MODES:
        u,v = (engine.run(mode,get,len(xs)) for engine in (H,L))
        check(u==v,'synthetic implementation',xs,d,mode,u,v)
        check((u['n'],u['winner'])==(n,w) and u['peak']<=4 and u['starts']==sorted(u['starts'])
              and u['W']<=4*u['T'] and u['T']>=max(d[:n]),'serial identity',xs,d,mode,u)
        if mode!='Q':
            check(u['issued']==u['finished']==n and u['W']==work and not u['cut'],'oversampling',xs,d,mode,u)
        else:
            check(u['W']==sum(min(d[j],u['T']-s) for j,s in enumerate(u['starts']))>=work,
                  'cancellation',xs,d,u)
        if runs:
            prev = runs[next(reversed(runs))]
            check(u['T']<=prev['T'] and all(y<=x for x,y in zip(prev['starts'][:n],u['starts'][:n],strict=True)),
                  'path dominance',xs,d,mode,prev,u)
        runs[mode] = u
    return runs


def extend(counts,u):
    # All existing classes and a fresh class, recursively up to equality renaming.
    if u==0:
        a,b = (sorted(counts,reverse=True)+[0,0])[:2]
        yield exact(a,b)
        return
    for i in range(len(counts)+1):
        v = list(counts)
        if i==len(v):
            v.append(1)
        else:
            v[i] += 1
        yield from extend(v,u-1)


def complete():
    states = set()
    raw = 0
    for n in range(8):
        for values in product(range(4),repeat=n):  # 3 known classes plus unknown
            c = Counter(values)
            u = c.pop(3,0)
            states.add((tuple(sorted(c.values(),reverse=True)),u))
            raw += 1
    count = 0
    for counts,u in sorted(states,key=lambda v:sum(v[0])+v[1]):
        a,b = (list(counts)+[0,0])[:2]
        possibilities = list(extend(counts,u))
        count += len(possibilities)
        low,high = min(possibilities),max(possibilities)
        labels = [i for i,n in enumerate(counts) for _ in range(n)]
        n = len(labels)+u
        p = H.admit(n,len(labels),Counter(labels))
        q = L.authorize(n,labels)
        check(p==q and F(*p[1][6])==high==exact(a+u,b) and F(*p[1][5])<=low
              and p[0]==(n<2 or high<=F(19,20)),'completion',counts,u,p,q,high)
    return raw,len(states),count


def run():
    assert __debug__
    checks = 0
    for a in range(33):
        for b in range(min(a,32-a)+1):
            z = exact(a,b)
            assert z==F(*H.ratio(a,b))==F(*L.probability(a,b))
            assert H.crosses(a,b)==L.hit(a,b)==(z>F(19,20))
            if a+b<32:
                assert exact(a+1,b)>=z>=exact(a,b+1)
            checks += 1
    assert [exact(a,b) for a,b in [(3,0),(4,0),(5,1),(6,1)]]==[F(15,16),F(31,32),F(120,128),F(247,256)]
    assert H.leaders({})==L.tally([])==(0,0)
    for k in (0,1):
        assert H.admit(k,0,{})[0] and L.authorize(k,[])[0]
    raw,distinct,extensions = complete()
    assert run_pair([7],[0])['G']['T']==0
    assert run_pair([9,1]*16,[0]*32)['G']['winner']==9
    assert run_pair(list(range(32)),[0,3,3,1]*8)['P']['n']==32
    # Six leading votes after a prefix of distinct nonleaders. Use the
    # six-vs-one boundary on the penultimate slot, never stop before it.
    penultimate = list(range(25))+[99]*6+[0]
    assert run_pair(penultimate,[1]*32)['G']['n']==31
    full = run_pair(['No']*32,[8,1,2,3]+[100]*28)
    assert full['S0']['T']==14 and all(full[k]['T']==8 and full[k]['issued']==4 for k in 'BPG')
    assert full['Q']['starts']==[0,0,0,0,1,2,3] and full['Q']['cost'][4:]==[7,6,5]
    assert full['Q']['T']==8 and full['Q']['W']==32
    xs = list('abab'+'b'*28)
    d = [10]+[1]*31
    z = run_pair(xs,d)
    assert z['S0']['winner']=='b' and z['S0']['n']==10
    assert [z[k]['T'] for k in ('S0','B','P','G')]==[19,12,12,11]
    assert z['G']['starts'][:7]==[0]*4+[1]*3 and z['G']['starts'][7]>1 and z['P']['starts'][4]==10
    evil = list('bbbaaaa'+'b'*25)
    example = run_pair(evil,[100]*3+[1]*29)
    order = sorted(range(example['Q']['issued']),key=lambda i:example['Q']['ends'][i])
    assert reference([evil[i] for i in order])==(4,'a') and example['S0']['winner']=='b'
    # In an arbitrary history, current low confidence cannot undo an earlier stop.
    assert reference(list('aaaabbbb'))==(4,'a') and not H.crosses(4,4) and not L.hit(4,4)
    # No labels are passed to a scheduler. Vary the label outside both kernels.
    for engine in (H,L):
        for mode in MODES:
            def trial(seq,lengths,gold):
                result = engine.run(mode,lambda j:(seq[j],lengths[j]))
                return result,int(result['winner']==gold)
            orig,ok = trial(xs,d,'b')
            clone,bad = trial(xs,d,'a')
            assert orig==clone and ok and not bad
            changed,_ = trial([{'a':4,'b':0}[x] for x in xs],d,0)
            assert changed['winner']==0 and all(orig[k]==changed[k] for k in orig if k not in ('events','winner'))
            assert [e[:1]+e[2:] for e in changed['events']]==[e[:1]+e[2:] for e in orig['events']]
            unseen,_ = trial(['No']*32,[0]*32,'b')
            assert orig['events'][0]==unseen['events'][0]
            # At t=1 slot 1 is still unobserved, and later launches are hidden.
            late,_ = trial(['x']+xs[1:4]+['z']*28,[90,1,1,1]+[0]*28,'x')
            if mode!='S0':
                assert orig['events'][1]==late['events'][1]
            else:
                assert orig['events'][1]==trial(xs[:1]+['x']*31,d[:1]+[0]*31,'x')[0]['events'][1]
            if mode in ('P','G'):
                blind,_ = trial(['a']*32,d,'a')
                assert (orig['events'][1][9]==blind['events'][1][9])==(mode=='P')
    print('Integer and completion checks',checks,raw,distinct,extensions,flush=True)
    verified = 0
    for xs in product((0,1),repeat=8):
        for durations in product((1,3),repeat=8):
            run_pair(xs,durations)
            verified += 1
    assert verified==65536
    return dict(passed=True,integer_pairs=checks,partial_patterns=raw,compressed=distinct,completions=extensions,
                binary_paths=verified,engines=2,methods=5,
                examples=['first hit and forced cap','31 stop','new labels, No, ties and zero times',
                          'simultaneous returns and wasted cancellations','blocked head',
                          'arrival order wrong winner','unsafe arbitrary history','rename, gold, unseen, gap'])
