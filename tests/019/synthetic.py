from itertools import combinations_with_replacement,product
from fractions import Fraction as F
from math import comb
from common import *
import numpy as np
import bind,pairs,score,selection,independent as alt,rebuild as pub


def b(e,l):
    r = selection.select(e,l)
    return F(r['B_num'],r['B_den'])


def case(e,l):
    t = max(e+l)
    return (F(l.count(t),l.count(t)+e.count(t)),F(len(l),len(e)+len(l)),b(e,l),
            sum(F(1+(x<y)-(x>y),2) for x,y in product(e,l))/(len(e)*len(l)))


def item(n,k,y=1):
    z = np.array([k]*(n-1)+[151643],dtype='<i4')
    return z.tobytes(),y,pairs.flags(z)


def toy(x,y,p):
    result = pairs.pick(x,y,p)
    other = alt.match([x,y],p)
    assert all(result[k]==v for k,v in other.items())
    return result


def run():
    assert case([-3,-1],[-2,-1,-1])==(F(2,3),F(3,5),F(5,9),F(2,3))
    assert case([-4],[-2,-6])==(1,F(2,3),F(1,2),F(1,2))
    assert case([-1],[-1]*3)==(F(3,4),F(3,4),F(1,2),F(1,2))
    seq = [list(t) for n in range(1,6) for t in combinations_with_replacement([-2,-1,0],n)]
    count = 0
    for x,y in product(seq,repeat=2):
        assert b(x,y)==alt.enumerate_b(x,y)==1-b(y,x)
        count += comb(max(len(x),len(y)),min(len(x),len(y)))
    assert len(seq)**2==3025 and count==14563
    assert b([0]*16,[0]*16)==F(1,2)
    assert b([-1]*16,[0]*16)==1 and b([0]*16,[-1]*16)==0
    assert score.scale(np.array([-.0000005,-.0000015]))[0]==-1
    assert score.scale(np.array([-.1000004]))[0]==score.scale(np.array([-.1]))[0]
    assert STEPS[:1]+STEPS[63:65]+STEPS[-1:]==(1,64,937,1000)
    for s in STEPS[:1]+STEPS[-1:]:
        assert bind.group(s,[s]*16,['k']*16,[b'a']*16,set())==b'a'
    for bad in ([b'b']+[b'a']*15,[b'b']*15):
        try:
            bind.group(1,[1]*16,['k']*16,bad,set())
        except AssertionError:
            continue
        raise AssertionError
    assert not bind.valid({'a','b'}) and not bind.valid({' '}) and not bind.valid({None}) and bind.valid({'a'})
    end = 151643
    for v in [[end],[1,2],[1,end,end],list(range(32))*4+[end],[2]*127+[end],[2]*4096]:
        assert pairs.flags(np.array(v))==alt.flags2(v)
    assert pairs.flags(np.array([1]*128+[end]))[-1] and not pairs.flags(np.array([1]*127+[end]))[-1]
    e = item(100,1)
    x,y = [e],[item(110,2),item(200,3)]
    r = toy(x,y,20)
    assert r['sets']['match']==[(0,0)] and r['triple'][1:4]==(0,0,1)
    assert selection.outcome('q',((1,0),(1000,1),1,1,20),r,[[(-4,-4)],[(-2,-2),(-6,-6)]])['matchW']==1
    assert not toy(x,[item(111,2),y[1]],20)['sets']['match']
    assert not toy(x,[y[0],y[0]],10)['triple']
    assert toy([e,e],[e,e],10)['sets']['same']==[(0,0)]
    assert toy([e],[item(100,1,0),y[0]],10)['reason']=='conflict'
    for p in (1024,1023):
        z = toy([item(1024,1)],[item(1024,3),item(1025,2)],p)
        assert bool(z['triple'])==(p==1023) and z['unrestricted']
    assert pub.mean([F(1),F(0)])!=F(1,4)
    assert pub.mean([])==NA
    for n,g,j,drop,v in [(1023,128,5,1,'support'),(1024,127,5,1,'support'),
        (1024,128,5,1,'late'),(1024,128,-5,-1,'early'),(1024,128,-5,0,'pause'),(1024,128,5,0,'pause')]:
        assert pub.gate(n,[g]*4,j,[drop]*4)==v
    assert pub.ready(1024,512000,512000) and not pub.ready(1023,512000,512000) and not pub.ready(1024,512000,511999)
    rows = []
    for i in range(4):
        x,y = [[item(10,1+k+16*j,int(bool(i&(1<<j)))) for k in range(16)] for j in (0,1)]
        t = toy(x,y,20)
        v = [[(-4,-4)]*16,[(-2,-2)]*16]
        row = selection.outcome(str(i),((1,0),(937,1),1,1,20),t,v)
        alt.check_result(row,[[(*m,n) for m,n in zip(side,w)] for side,w in zip((x,y),v)],t)
        rows.append(row)
    mat = [dict(cell=c,N3=int(c=='E1L1'),SE=0,SL=0,SA=0) for c in pub.CELLS]
    dual = pub.summary(rows,mat)
    assert dual['decision'][0]['J']==50 and dual['decision'][0]['D_pp']==F(50,3)
    assert pub.summary([], [dict(t,N3=0) for t in mat])['decision'][0]['J']==NA
    return dict(sequences=len(seq),two_sides=len(seq)**2,subset_pairs=count,examples=3,coverage_classes=4,
        guards='group, gts, EOS, loop, duplicate, conflict, 10 percent, 2048, tie, sign, gate, missing')
