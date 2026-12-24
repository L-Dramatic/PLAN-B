"""Synthetic only. No experiment file reads."""
from collections import Counter
from fractions import Fraction as F
import primary as a
import alternate as b
from metrics import bounds,evaluate,decomposition,paired,moments
from verify import contribution
from audit import enumeration


def suite():
    assert __debug__
    for total,bit in [(15624,'0'),(15625,'0'),(15626,'1')]:
        for eq in [False,True]:
            x,y = ['x',5000],['x' if eq else 'y',total-5000]
            assert a.visible(eq,x[1],y[1])==b.signal(x,y)==b.signal(y,x)==str(int(eq))+bit
    yield 'strict threshold and symmetry'
    rows = [(str(j),s,F(d<0),F(d>0)) for s,pair in zip(a.CELLS['T'],[(1,0),(-1,0),(1,-1),(0,1)])
            for j,d in enumerate(pair)]
    table = a.freeze(rows)
    assert table==b.learn([(q,s,c-i) for q,s,i,c in rows])
    assert ''.join(x['action'] for x in table['T'].values())=='CIIC'
    assert [x['net'] for x in table['T'].values()]==['1','-1','0','1']
    for s in a.CELLS['T']:
        assert tuple(a.choose(table,s).values())==b.decide(table,s)
    for empty in ([],[('q','00',F(1,2),F(1,2))]):
        assert set(x['action'] for x in a.freeze(empty)['T'].values())=={'I'}
    yield 'eight rows / source tie / unsupported / constant'
    d = dict(zip(a.CELLS['T'],[1,-1,0,1]))
    ceiling = bounds(2,3,8,4,d,8)
    assert ceiling['V_T']*8==4 and ceiling['H']==-50 and enumeration(list(d.values()))[0]==2
    assert evaluate(dict(I=3,C=2,L=0,T=2),4)['best']=='I'
    assert evaluate(dict(I=1,C=2,L=0,T=2),3)['best']=='C'
    yield '16 tables / L dominates / changing comparator'
    for u in [-1,0,1]:
        states = {'00':Counter([F(u)]),'01':Counter([F(-u)])}
        assert decomposition(states,{'00':'C','01':'I'})==(1,contribution(2,1,u,0))
        assert contribution(2,1,u,0)==50*u
        assert decomposition(states,{'00':'C','01':'C'})==(2,0)
        assert contribution(2,2,0,0)==0
    assert paired([moments(Counter([F(1),F(-1)]))])['mcse_pp']==100
    yield 'within signs / constant actions / paired SE'
    v = {0:['a',50000],1:['b',50000],2:['c',1]}
    w = {0:['a',75000],1:['c',75000]}
    for nr,flow in [(False,[2,0,0,1,1,1,0]),(True,[0,1])]:
        paths = a.replay(flow,v,w,nr)
        assert paths['G']['cost']==250000 and len(paths['G']['paid'])==2
        assert paths['G']['stop']==(None if nr else [4,1,125000])
        assert paths['I']['stop']==(None if nr else [7,0,50000])
        state,tabs,tops,scores,fees = b.evaluate(v,w,'a',flow,paths,nr)
        assert a.pilot(v,paths)==state==('01' if nr else '11')
        assert a.votes(v,w,paths)==tabs and a.costs(v,paths)==fees
        assert tabs['C']['a']==(8 if nr else 16)
        if nr:
            assert tops['I']==['a','b'] and scores['I']==(2,1,F(1,2),1)
            assert a.score(a.top(tabs['I']),'b')['F']==0
    yield 'repeat / permutation / invalid slot / prefix two / exact and excess / native ties'
    for state in a.CELLS['T']:
        for flip in (False,True):
            for rename in (False,True):
                x = 'renamed' if rename else 'x'
                parents = [[x,3000],[x if state[0]=='1' else 'z',12625+int(state[1])]]
                if flip:
                    parents.reverse()
                for z,price,g in [('x',300,'x'),('z',41000,'other')]:
                    left = dict(enumerate(parents+[['end',price]]))
                    right = {i:[z,price] for i in left}
                    path = a.replay([0,1,2],left,right,True)
                    s = a.pilot(left,path)
                    other = b.evaluate(left,right,g,[0,1,2],path,True)[0]
                    assert state==s==other and tuple(a.choose(table,s).values())==b.decide(table,state)
    yield 'all states invariant to labels / exchange / future costs / children / reference'
