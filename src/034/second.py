"""Independent direction, transition and repeat-first reconstruction."""
from fractions import Fraction as F
from math import fsum,sqrt
from collections import Counter

def alternate(v):
    signs=[int(x>0)-int(x<0) for x in v]
    tab={(1,-1):'both',(-1,1):'reverse',(-1,-1):'b',(1,1):'a'}
    x,y,j,l=signs
    return tab.get((x,y),'tie'),tab.get((j,l),'tie'),[x+1,1-y,1+j,1-l]

def measures(gaps):
    out={k:[] for k in ['S','K','H','mean']}
    for j in range(len(gaps)-4,-1,-4):
        a,b,c,d=gaps[j:j+4]
        v=(a,-b,c,-d)
        out['K'].append(int(min(v[:2])>0))
        out['S'].append(int(min(v[2:])>0))
        out['H'].append(int(min(v)>0))
        out['mean'].append(sum((x>0)+(x>=0) for x in v))
    return {k:v[::-1] for k,v in out.items()}

def check(x,y,unit,rec,qs,rs):
    R=len(rs)
    n=len(qs)
    totals=[0]*n
    byrepeat=[]
    for b in range(R):
        difference=0
        for i in (2*b+1,2*b):
            changes=Counter(zip(x[i],y[i],strict=True))
            difference+=sum((a-c)*count for (a,c),count in changes.items())
            for j in reversed(range(n)):
                totals[j]+=x[i][j]-y[i][j]
        byrepeat.append(F(difference,unit*2*n))
    byquestion=[F(v,unit*2*R) for v in totals]
    assert rs==byrepeat and qs==byquestion
    for what,arr in [('left_total',x),('right_total',y)]:
        assert rec[what]==sum(F(sum(a),unit) for a in reversed(arr))
    avg=100*sum(byrepeat)/R
    assert rec['delta']==float(avg)
    lower=[]
    for col,values,c in [('R',byrepeat,2.132),('Q',byquestion,1.96)]:
        m=len(values)
        err=100*sqrt(fsum(float((x-avg/100)**2) for x in reversed(values))/(m-1)/m)
        lower.append(float(avg)-c*err)
        for field,actual in [('se',err),('lo',float(avg)-c*err),('hi',float(avg)+c*err)]:
            assert abs(rec[col+'_'+field]-actual)<=1e-8
    return float(avg),sum(v>0 for v in rs),min(lower)

def decision(other):
    d,n,lo=other['B','DU','S']
    bad=(other['T','DU','S'][0]<=0 or min(other['B','DU',k][0] for k in ['H','mean'])<0 or
         min(other['B',pair,'IF'][0] for pair in ['DU','DA'])< -2)
    return 2 if d<=0 else 3 if lo<=0 or d<2 or n<=11 else 4 if bad else 5
