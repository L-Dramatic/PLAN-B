"""Public standard-library checks. No project caches."""
import sys
sys.path.insert(0,'src/035')
from metrics import *
import audit

for g in product((-1.,0.,1.),repeat=4):
    q=classify(g)
    assert q==audit.alternate(g)
    assert q['K']==(g[0]>0>g[1]) and q['S']==(g[2]>0>g[3])
assert classify([1e-200,-1e-200,0.,0.])['types']==['both','tie']
for items in [list(product((0,1),repeat=4))*16,[(1,0,1,0)]*256,[(1,0,0,1)]*256,[(0,1,1,0)]*256]:
    r,s,j,h=audit.reconstruct(Counter(items))
    v,m=four(items)
    v.update({k:m['delta'][k] for k in ['se','lo','hi']})
    audit.compare(v,r)
    for k in FUNCS:
        audit.compare(m[k],s[k])
    assert j==Counter((c-a,d-b) for a,b,c,d in items)
    audit.compare(aggregate([c*d-a*b for a,b,c,d in items]),h)
    if all(a==c and b==d for a,b,c,d in items):
        assert v['delta']==v['C']==0 and m['delta']['zero']==1
x=[F(1,3),F(0),F(2,3)]
y=[F(1,6),F(1),F(3,7)]
audit.compare(paired(x,y),audit.check_pair(x,y))
assert (F(1)+F(0,3))/2!=F(1,4)
args=[3,0.1,3,1,2,-2,-2,-2]
for i,v,expect in [(0,3,5),(0,0,2),(0,-1,2),(0,2.999,3),(1,0,3),(2,2,3),(3,0,3),(4,2.001,4),(5,-2.01,4),(6,-2.01,4),(7,-2.01,4)]:
    a=args.copy()
    a[i]=v
    assert decide(*a)==audit.decision(*a[:4],[-a[4],*a[5:]])==expect
assert decide(0,0,0,-1,8,-10,-10,-10)==2
assert decide(1,0,0,-1,8,-10,-10,-10)==3
print('PASS 81 classifications, tiny signs, 16-cell moments, identities, paired exact IF, degenerate SE, thresholds')
