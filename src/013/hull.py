"""Independent lower hull with support-line certificate and canonical tie resolution."""
from fractions import Fraction as F


def optimum(names,values,cap):
    cheapest = {}
    for label in names:
        x,z = values[label]
        cheapest[x] = min(cheapest.get(x,z),z)
    hull = []
    for x,z in sorted(cheapest.items()):
        while len(hull)>1:
            a,u = hull[-2]
            b,v = hull[-1]
            if (v-u)*(x-b)<(z-v)*(b-a):
                break
            hull.pop()
        hull.append((x,z))
    low = min(hull,key=lambda t:t[1])
    if low[0]<=cap:
        value = F(low[1])
        slope = F(0)
    else:
        (a,u),(b,v) = next((l,r) for l,r in zip(hull,hull[1:]) if l[0]<=cap<r[0])
        slope = F(v-u,b-a)
        value = u+slope*(cap-a)
    assert slope<=0
    touch = []
    left = right = equal = 0
    single = None
    for i in names:
        x,z = values[i]
        left += x<cap
        right += x>cap
        equal += x==cap
        gap = z-value-slope*(x-cap)
        assert gap>=0
        if gap==0:
            touch.append(i)
        if single is None and x<=cap and z==value:
            single = i
    n = left+equal+left*right
    if single is not None:
        cost = values[single][0]
        return dict(i=single,j='NA',p=F(1),q=F(0),cost=cost,slack=cap-cost,Z=value,vertices=n)
    for pos,i in enumerate(touch):
        x,z = values[i]
        for j in touch[pos+1:]:
            y,t = values[j]
            if (x-cap)*(y-cap)<0:
                p = F(cap-y,x-y)
                assert p*z+(1-p)*t==value and p*x+(1-p)*y==cap
                return dict(i=i,j=j,p=p,q=1-p,cost=cap,slack=0,Z=value,vertices=n)
    raise AssertionError('No supporting pair')
