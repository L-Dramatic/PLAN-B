"""Hard outcomes first. Two distinct units of variation, exact paired moments."""
from fractions import Fraction as F
from collections import Counter
from statistics import median
from math import sqrt
from itertools import product

def credit(v):
    return 1+(v>0)-(v<0)

def shape(x,y):
    if x*y==0:
        return 'tie'
    if x>0:
        return 'both' if y<0 else 'a'
    return 'b' if y<0 else 'reverse'

def classify(g):
    a,b,c,d=g
    K,S=shape(a,b),shape(c,d)
    codes=[credit(v) for v in (a,-b,c,-d)]
    return K,S,codes

def state(k,s):
    return ('none','S','K','both')[2*int(k)+int(s)]

def cells(a,b):
    ct=Counter(zip(a,b,strict=True))
    assert sum(ct.values())==len(a)
    return dict(both=ct[1,1],D_only=ct[1,0],U_only=ct[0,1],neither=ct[0,0])

def moments(x,y,unit):
    # x,y indexed by b then half in adjacent rows, each row contains every question.
    n=len(x[0])
    R=len(x)//2
    assert n>1 and len(x)==len(y)==2*R and R>1 and all(len(v)==n for v in x+y)
    left=sum(map(sum,x))
    right=sum(map(sum,y))
    q=[F(sum(a)-sum(b),2*R*unit) for a,b in zip(zip(*x),zip(*y))]
    r=[F(sum(x[i])+sum(x[i+1])-sum(y[i])-sum(y[i+1]),2*n*unit) for i in range(0,2*R,2)]
    assert sum(q)/n==sum(r)/R==F(left-right,2*R*n*unit)
    delta=float(100*sum(q)/n)
    rec=dict(n=n,R=R,left_total=F(left,unit),right_total=F(right,unit),
        left_mean=F(left,2*n*R*unit),right_mean=F(right,2*n*R*unit),delta=delta)
    for values,k,d,z in [(q,'Q',n,1.96),(r,'R',R,2.132)]:
        a,b=sum(values),sum(v*v for v in values)
        se=100*sqrt((b-a*a/d)/(d*(d-1)))
        rec.update({k+'_sum':a,k+'_sq':b,k+'_se':se,k+'_lo':delta-z*se,k+'_hi':delta+z*se,k+'_zero':int(not se)})
    rec.update(positive=sum(v>0 for v in r),zero=r.count(0),negative=sum(v<0 for v in r),
        minimum=float(100*min(r)),median=float(100*median(r)),maximum=float(100*max(r)))
    return rec,q,r

def contrasts():
    for h in 'BT':
        for pair in ['DU','DA','UA']:
            for key in (['S','K','H','mean','IF'] if pair=='DU' else ['H','mean','IF']):
                yield h,pair,key

def first(d,q,r,pos,t,h,mean,du,da):
    if d<=0:
        return 2
    if d<2 or q<=0 or r<=0 or pos<12:
        return 3
    if t<=0 or h<0 or mean<0 or du< -2 or da< -2:
        return 4
    return 5

def judge(data):
    main=data['B','DU','S']
    d,q,r,pos=[main[k] for k in ('delta','Q_lo','R_lo','positive')]
    t=data['T','DU','S']['delta']
    h,m,g=[data['B','DU',k]['delta'] for k in ('H','mean','IF')]
    a=data['B','DA','IF']['delta']
    risk=any(min(rec['Q_lo'],rec['R_lo'])< -2 for (head,pair,key),rec in data.items() if key=='IF')
    return dict(trigger=first(d,q,r,pos,t,h,m,g,a),delta=d,Q_lo=q,Q_hi=main['Q_hi'],R_lo=r,R_hi=main['R_hi'],
        positive=pos,T=t,H=h,mean=m,IF_DU=g,IF_DA=a,T_alarm=int(t<=0),H_alarm=int(h<0),
        mean_alarm=int(m<0),DU_alarm=int(g< -2),DA_alarm=int(a< -2),IF_risk=int(risk))
