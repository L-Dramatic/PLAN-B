"""Deterministic tests without a private workspace or tensor library."""
import sys
sys.path.insert(0,'src/034')
from statistics34 import *
from design import plan,choose
import second
from math import exp,log,cosh,isclose

for b in range(16):
    x=plan(b)
    for g in range(512):
        for k in 'DU':
            assert {q^2 for q in choose(b,g,k,0)}==set(choose(b,g,k,1))
    assert len({i//2 for i in x['D0']})==512 and len({i//2 for i in x['U1']})==1024
for v in product(range(-2,3),repeat=4):
    k,s,c=classify(v)
    assert (k,s,c)==second.alternate(v)
    a,b,x,y=v
    assert (k=='both')==(a>0>b) and (s=='both')==(x>0>y)
    C,t=(a+b)/2,(a-b)/2
    assert isclose(log(1+exp(-a))+log(1+exp(b)),log(2*(cosh(t)+cosh(C)))-t)
assert classify((0,-1,1,1))==('tie','a',[1,2,2,0])
# One win on an isolated edge vs three losses in a second question.
assert (F(1)+F(0,3))/2!=F(1,4)
x=[[1,0,1],[0,1,0]]*16
y=[[0,0,0],[0,1,0]]*16
for a,b in [(x,y),(x,x),(y,x)]:
    rec,q,r=moments(a,b,1)
    assert len(q)==3 and len(r)==16 and rec['R_zero']
    assert rec['Q_zero']==(a==b)
    second.check(a,b,1,rec,q,r)
assert cells([1,0,1,0],[0,1,1,0])==dict(both=1,D_only=1,U_only=1,neither=1)
rec,q,r=moments([[F(1,3),F(0)],[F(1,5),F(1)]]*16,[[0,0]]*32,1)
second.check([[F(1,3),F(0)],[F(1,5),F(1)]]*16,[[0,0]]*32,1,rec,q,r)
args=[2,1,1,12,1,0,0,-2,-2]
assert first(*args)==5
for i,v,c in [(0,0,2),(0,1.999,3),(1,0,3),(2,0,3),(3,11,3),(4,0,4),(5,-.1,4),(6,-.01,4),(7,-2.1,4),(8,-2.1,4)]:
    vals=args.copy()
    vals[i]=v
    assert first(*vals)==c
assert first(0,0,0,0,0,-1,-1,-3,-3)==2
print('PASS complementary design swap balance 625 directions loss identity unequal IF weights repetition units degenerate intervals stop gates')
