from common import *
from select21 import choose,alternate,sample,key
from array import array
from student import stat_lp,score_slots
from join21 import validate_swap
import metrics,rebuild,random

def tests():
    def seq(x,n=100):
        return (array('i',[x]*(n-1)+[EOS]).tobytes(),1)
    a,b,c=seq(1),seq(2,110),seq(3,105)
    bad=(array('i',[1,EOS,EOS]).tobytes(),1)
    e,l=[a,a,bad],[a,b,b,c]
    for fun in [choose,alternate]:
        assert fun([],l,1)==(None,None)
        assert fun(e,l,1938)[1]==(10,0,1,3)
        assert fun(e,l,1939)[1] is None
        assert fun(e,[c,seq(2,111)],1)[1] is None
        assert fun(e,[c,b],1938)[1]==(10,0,0,1)
    try:
        choose(e,[(a[0],0)],1)
    except AssertionError:
        pass
    else:
        raise ValueError('conflict')
    rng=random.Random(SEED)
    def blind(items):
        return choose([x[:2] for x in items],l,1)
    assert blind([(*x,rng.random()) for x in e])==blind([(*x,rng.random()) for x in e])
    for n in (31,32,49):
        good={c:[c+str(i) for i in range(n)] for c in CELLS}
        k,sel=sample(good)
        assert k==min(48,n)
        for c in CELLS:
            assert sel[c]==sorted(good[c],key=key)[:k if k>=32 else 0]
    # Synthetic next-token scores. Detect offset, prompt leakage and value masking.
    ids=[1,2,3,4,EOS]
    def score(pos):
        return [-float(1+abs(ids[i+1]-ids[j])) for i,j in pos]
    assert score(score_slots(2,3))==[-1.]*3
    for pos in [[(0,2),(1,3),(2,4)],score_slots(1,4),[(i,j) for i,j in score_slots(2,3) if ids[j]!=EOS]]:
        assert score(pos)!=[-1.]*3
    assert stat_lp([-.125,-.375])==(-.5,-.25,-250000,-125000)
    toy=[]
    for cell in CELLS:
        r=dict(cell=cell,qid=cell,rank=1)
        for k,v in [('W',14000),('X1',-7000),('X2',7000)]:
            r.update({k+f:x for f,x in dict(d=v,dn=v,R=1,N=1,S=0,ratio='0',gap=1,flip=0,reverse=0).items()})
        toy.append(r)
    for v in (-5001,-5000,0,5000,5001):
        assert metrics.edge(dict(r,Wd=v),'W')[1]==sign(v)*(abs(v)>5000)
    assert metrics.fourths(dict(r,WR=0,X1R=0,X2R=0))==0
    assert metrics.fourths(dict(r,Wd=0,X1d=0,X2d=0))==0
    validate_swap(toy)
    out=metrics.compute(toy)
    assert rebuild.decision(toy,out)==7
    assert metrics.interval(toy)[0]==(50,50)
    assert [out['summary'][0][a] for a in ['W_R','X_R','D']]==[100,50,50]
    assert metrics.measure([toy[0],dict(toy[1],WR=-1)],'x')[0]['W_R']==50
    late=[dict(r,X1d=-22000,X2d=-8000) for r in toy]
    assert metrics.compute(late)['decision'][0]['stage']==5
    m=dict(clear_W=60,clear_X=60,W_R=60,G_W=5,D=10,G_X=3,B_X=79)
    assert metrics.gate(m,(1,9),[m],[m])['stage']==7
    assert metrics.gate(m,(0,9),[m],[m])['stage']==4
    assert metrics.gate(m,(1,9),[dict(m,D=0)],[m])['stage']==4
    assert metrics.gate(m,(1,9),[dict(m,G_W=0)],[m])['stage']==6
    assert metrics.gate(dict(m,B_X=80),(1,9),[m],[m])['stage']==5
    assert metrics.gate(dict(m,clear_X=59),(1,9),[m],[m])['stage']==2
    assert metrics.gate(dict(m,W_R=59),(1,9),[m],[m])['stage']==3
    return dict(toy=[100,50,50],counterexample=5,rejections=['offset','prompt','EOS mask'],
                preflight='selection, alternate, boundaries, hash, replacement, swap, drop, interval and exact gates passed')
