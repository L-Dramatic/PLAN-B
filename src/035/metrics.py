"""Question-level primary calculations with exact moments."""
from fractions import Fraction as F
from itertools import product
from collections import Counter
from math import sqrt

LABELS=('both','a','b','reverse','tie')
STATES=('both','K','S','none')
FUNCS=('delta','C','I','G','R')
def pattern(a,b):
    if a==0 or b==0:
        return 'tie'
    if a>0:
        return 'both' if b<0 else 'a'
    return 'b' if b<0 else 'reverse'

def classify(g):
    a,b,c,d=g
    x,y=pattern(a,b),pattern(c,d)
    k,s=int(x=='both'),int(y=='both')
    codes=[1+int(v>0)-int(v<0) for v in (a,-b,c,-d)]
    return dict(K=k,S=s,H=k*s,mean=F(sum(codes),8),state=STATES[3-2*k-s],
                types=[x,y],codes=codes)

def metrics(v):
    a,b,c,d=v
    return (d-b,a-c,d-b+a-c,a-b,a-d)

def aggregate(x):
    n=len(x)
    total=sum(x)
    ss=sum(v*v for v in x)
    avg=F(total,n)
    se=100*sqrt((ss-F(total*total,n))/(n*(n-1)))
    delta=float(100*avg)
    return dict(n=n,total=total,squares=ss,pp=delta,se=se,lo=delta-1.96*se,hi=delta+1.96*se,zero=int(not se))

def paired(x,y):
    diff=[a-b for a,b in zip(x,y,strict=True)]
    return dict(left=sum(x),right=sum(y),left_mean=F(sum(x),len(x)),right_mean=F(sum(y),len(y)),
                up=sum(z>0 for z in diff),down=sum(z<0 for z in diff),same=diff.count(0),
                **aggregate(diff))

def four(block):
    n=len(block)
    a,b,c,d=map(sum,zip(*block))
    summary=dict(n=n,KK=a,KS=b,SK=c,SS=d,only_S=sum(d1 and not b1 for a1,b1,c1,d1 in block),
        only_K=sum(b1 and not d1 for a1,b1,c1,d1 in block),both=sum(b1*d1 for a1,b1,c1,d1 in block),
        neither=sum(not (b1 or d1) for a1,b1,c1,d1 in block))
    for k in ['KK','KS','SK','SS']:
        summary['M_'+k]=100*summary[k]/n
    rows={key:aggregate(x) for key,x in zip(FUNCS,zip(*map(metrics,block)),strict=True)}
    summary.update({k:v['pp'] for k,v in rows.items()})
    summary['ratio']=str(F(d-b,a-b)) if a>b else 'NA'
    assert summary['R']==summary['G']-summary['delta'] and summary['I']==summary['delta']+summary['C']
    return summary,rows

def decide(delta,lo,wins,native,c,h,du,da):
    if delta<=0:
        return 2
    if delta<3 or lo<=0 or wins<3 or native<=0:
        return 3
    if c>2 or min(h,du,da)< -2:
        return 4
    return 5

def test_result(overall,folds,comp):
    row=overall['shared']
    d=row['delta']
    lower=row['lo']
    wins=sum(x['delta']>0 for x in folds if x['scale']=='shared')
    other=overall['native']['delta']
    flags=dict(delta_nonpositive=int(d<=0),below_three=int(d<3),interval=int(lower<=0),
            too_few=int(wins<3),native_nonpositive=int(other<=0),gap_nonpositive=int(row['G']<=0))
    values=[]
    for scale in ['shared','native']:
        risks=[]
        for alias,pair,k in [('K','SK','K'),('H','SK','H'),('IF','SK','IF'),('IF_A','SA','IF')]:
            v=comp[scale,pair,k]
            flags[scale+'_'+alias+'_alarm']=int(v['pp']< -2)
            flags[scale+'_'+alias+'_risk']=int(v['lo']< -2)
            risks.append(v['lo']< -2)
            if scale=='shared':
                values.append(v['pp'])
        flags[scale+'_risk']=int(any(risks))
    assert values[0]==-row['C']
    stop=decide(d,lower,wins,other,row['C'],*values[1:])
    return dict(trigger=stop,delta=d,lo=lower,hi=row['hi'],wins=wins,native=other,C=row['C'],
             H=values[1],IF=values[2],IF_A=values[3],**flags)
