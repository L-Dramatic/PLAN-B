"""Synthetic suite. No private cache decoding."""
import sys
from itertools import product
from store import *
import primary,alternate
sys.path.insert(0,'tests/012')
import ticks


def case(x,d):
    outputs = {}
    def source(i):
        return x[i],d[i]
    for m in MODES:
        a = primary.run(m,source,len(d))
        b,_ = alternate.run(m,source,len(d))
        check(a==b,'synthetic disagreement',x,d,m,a,b)
        ticks.inspect(m,x,d,a)
        if m=='S0':
            n,w,v = a['n'],a['work'],a['winner']
        assert (a['n'],a['winner'])==(n,v) and a['cost'][:n]==list(d[:n])
        assert None not in a['ends'][:n] and sum(a['tau'])==a['V']
        assert sum((j+1)*z for j,z in enumerate(a['tau']))==a['work']
        if m in ('F','R'):
            assert a['work']<=w+w//20 and n<=len(a['starts'])<=n+1
            assert m!='F' or sum(a['pre'])<=w//20
            assert all(u<=v for u,v in zip(a['ends'][:n],outputs['G']['ends']))
        if m=='G':
            assert w==a['work'] and len(a['starts'])==n
        outputs[m] = a
    return outputs


def examples():
    x = 'a'*32
    d = [100,20,20,20]+[100]*28
    t = case(x,d)
    short = case(x,d[:4]+[2]+d[5:])
    exact = case(x,d[:4]+[4]+d[5:])
    changed = case('aaaab'+'a'*27,d[:4]+[2]+d[5:])
    hidden = case('zaaa'+'b'*28,[120,20,20,20]+[7]*28)
    renamed = case([42]*32,d)
    for m in ('F','R'):
        a = t[m]
        assert (a['n'],a['V'],a['work'],a['cost'][-1])==(4,100,164,4)
        assert a['events'][1][5:10]==[80,0,0,4,4] and a['events'][2][11]==[5]
        assert short[m]['work']==162 and short[m]['ends'][-1]==22 and len(short[m]['starts'])==5
        assert exact[m]['ends'][-1]==24 and not exact[m]['events'][2][11]
        assert short[m]['events']==changed[m]['events'] and changed[m]['winner']=='a'
        assert hidden[m]['events'][:2]==a['events'][:2] and renamed[m]['events']==a['events']
    a = 'b'+'a'*31
    costs = [100,20,20,20,100,20,20]+[100]*25
    z = case(a,costs)
    assert z['S0']['n']==7 and z['S0']['winner']=='a' and z['S0']['work']==300 and z['G']['V']==200
    for m,b,extra in [('F',4,7),('R',8,11)]:
        e = z[m]
        hundred,twenty = [r for r in e['events'] if r[0] in (100,120)]
        assert hundred[5:10]==[164,4,0,8,b] and hundred[12]==[5] and hundred[15]==5
        assert twenty[5]==224 and twenty[9]==3 and e['V']==196 and e['work']==300+extra
    win = case('baaab'+'a'*27,costs[:7]+[150]+costs[8:])
    assert win['R']['V']<win['F']['V'] and win['R']['pre'][7]>win['F']['pre'][7]
    scale = case(x,[8,1,2,3]+[100]*28)
    assert all(scale[m]['work']==14 and scale[m]['V']==8 for m in 'GFR')
    assert scale['Q']['work']==32 and scale['Q']['ends'].count(None)==3
    old = case('abab'+'b'*28,[10,1,1,1,5,6,7,20,1,1]+[1]*22)
    assert old['G']['tau']==[21,1,2,6] and old['G']['V']==30 and old['G']['work']==53
    assert sum((p-g)*f for p,g,f in zip([22,0,1,7],old['G']['tau'],[30,40,45,48]))==-7
    assert case(['ERR','No']*16,[0]*32)['R']['winner']=='ERR'
    assert case(list(range(32)),[1,1,0,1]*8)['F']['n']==32
    assert case(['']*32,[5]*32)['G']['work']==20
    partial = case(x,[21,20,20,20]+[30]*28)
    assert partial['R']['work']==82 and partial['R']['ends'][-1] is None
    return {m:[win[m]['V'],win[m]['work'],win[m]['n']] for m in 'GFR'}


if __name__=='__main__':
    assert __debug__
    h = history()
    sources = [R/'TASK.md',*sorted(Path('src/012').glob('*.py')),*Path('tests/012').glob('*.py')]
    tested = {f.as_posix():sha(f) for f in sources}
    win = examples()
    print('Examples passed',win,flush=True)
    count = 0
    for x in product((0,1),repeat=8):
        for d in product((1,20),repeat=8):
            try:
                case(x,d)
            except Exception:
                check(False,'first binary failure',x,d)
            count += 1
        if count%16384==0:
            print('binary paths',count,now(),flush=True)
    assert count==65536 and all(sha(Path(k))==v for k,v in tested.items())
    save(P/'tests.json',dict(time=now(),passed=True,history=h,tested=tested,binary=count,
                              methods=MODES,clocks=3,promotion_example=win))
    save(P/'tests.lock.json',dict(time=now(),files={'tests.json':sha(P/'tests.json')}))
    for k in ('tests.json','tests.lock.json'):
        (P/k).chmod(stat.S_IREAD)
