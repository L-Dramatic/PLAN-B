"""Standard-library verification, no data, private environment or model needed."""
import sys,json,inspect
from itertools import product
sys.path.insert(0,'src/033')
from prepare import screen,permutation,project_lines
from project import ranks,pair
from views import wrap,render,Boundary
from metrics import *
import audit
from io import BytesIO

assert ranks([1,0,8,6],['a','a ','b','b'],1,1)==[3]
class Fake:
    def open(self,mode):
        return BytesIO(b'1\nforbidden\n3\n')
assert project_lines(Fake(),{0,2})=={0:1,2:3}
z=dict(prompt='p',response_a='a',response_b='b',criteria_x='x',criteria_y='y',scenario_x='X',scenario_y='Y')
f=lambda x,y:[0]*1536
used=set()
assert screen(z,set(),used,f)[0]=='ok'
assert screen(dict(z,response_a='b',response_b='a'),set(),used,f)[0]=='repeat'
assert screen(z,used,set(),f)[0]=='repeat'
assert screen(z,set(),set(),lambda x,y:[0]*1537)[0]=='length'
for k,v,reason in [('prompt',' ','empty'),('response_b','a','answer'),('criteria_y','x','standard'),('scenario_x','Y','scenario')]:
    assert screen(dict(z,**{k:v}),set(),set(),f)[0]==reason
assert json.loads(json.dumps(wrap('x','p'))).endswith('situation.\n\nx\n\nRequest:\np')
try:
    render(None,'<|im_start|>','d')
except Boundary:
    pass
else:
    raise AssertionError()
for seed in range(33033,33036):
    p,q=permutation(37,seed)
    assert [q[i] for i in p]==list(range(37))
for g in product(range(-2,3),repeat=4):
    a=item(g)
    assert a==audit.reverse_item(g)
    x,y,u,v=g
    j=item((-y,-x,-v,-u))
    assert a['state']==j['state'] and a['H']==j['H']
    assert (a['K']=='both')==(x-y>abs(x+y))
    for m in ('H','K','S','mean'):
        assert metric(a,m)==audit.value(j,m)
assert item((0,0,1,-1))['codes']==[1,1,2,2]
for x,y,t in [(4,1,1.5),(-1,3,-2)]:
    assert (x-y)/2==t and t-x==-t-y==-(x+y)/2
    for a,b in product(range(-4,5),repeat=2):
        assert ((a-t)**2+(b+t)**2)/4==(((a+b)/2)**2+((a-b)/2-t)**2)/2
v=[F(2,3),F(1,2)]
assert moments(v,v,1.96)['se']==0
audit.check(moments(v,v[::-1],1.96),v,v[::-1],1.96)
for args,want in [((0,-1,0,-1,-1,-3,-3),2),((2,0,5,1,0,0,0),3),((2,1,5,0,0,0,0),4),
                  ((2,1,5,1,0,-2,-2),5),((1.99,1,5,0,-1,-3,-3),3),((3,1,4,1,0,0,0),3)]:
    assert decide(*args)==want
print('PASS isolation template permutation 625 classifications identities ties thresholds')
