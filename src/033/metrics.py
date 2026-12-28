from fractions import Fraction as F
from collections import Counter
import math

def credit(x):
    return 1+int(x>0)-int(x<0)

def pattern(x,y):
    if x==0 or y==0:
        return 'tie'
    if x>0:
        return 'a' if y>0 else 'both'
    return 'b' if y<0 else 'reverse'

def item(g):
    a,b,c,d=g
    low,high=max(b,d),min(a,c)
    state='H' if low<0<high else 'W' if low<high else 'X' if a>b and c>d else 'F'
    codes=[credit(z) for z in [a,-b,c,-d]]
    K,S=pattern(a,b),pattern(c,d)
    return dict(K=K,S=S,H=int(state=='H'),state=state,codes=codes)

def metric(row,name):
    if name=='mean':
        return F(sum(row['codes']),8)
    if name=='H':
        return row['H']
    return int(row[name]=='both')

def moments(x,y,z):
    e=[F(i)-F(j) for i,j in zip(x,y,strict=True)]
    n=len(e)
    s=sum(e)
    ss=sum(v*v for v in e)
    diff=float(100*s/n)
    se=100*math.sqrt((ss-s*s/n)/(n*(n-1)))
    return dict(n=n,left_sum=str(sum(x)),right_sum=str(sum(y)),sum_diff=str(s),sum_sq=str(ss),
        up=sum(v>0 for v in e),down=sum(v<0 for v in e),same=e.count(0),delta=diff,se=se,
        lower=diff-z*se,upper=diff+z*se,identical=int(ss==0))

def decide(D,lo,gain,H,mean,K,guard):
    if D<=0:
        return 2
    if D<2 or lo<=0 or gain<5:
        return 3
    if H<=0 or mean<0 or K< -2 or guard< -2:
        return 4
    return 5

def changes(pairs,warnings,guard):
    D=min(x['delta'] for x in pairs)
    lo=min(x['lower'] for x in pairs)
    hi=min(x['upper'] for x in pairs)
    w={x['metric']:x['delta'] for x in warnings}
    IF=guard['delta']
    trigger=decide(D,lo,w['S'],w['H'],w['mean'],w['K'],IF)
    return dict(D=D,lower=lo,upper=hi,strongest=''.join(x['control'] for x in pairs if x['delta']==D),
        gain=w['S'],H=w['H'],mean=w['mean'],K=w['K'],IF=IF,H_alarm=int(w['H']<=0),
        mean_alarm=int(w['mean']<0),K_alarm=int(w['K']< -2),IF_alarm=int(IF< -2),
        IF_risk=int(guard['lower']< -2),trigger=trigger)

def describe(rows,head):
    n=len(rows)
    out=dict(head=head,n=n)
    for j,k in enumerate(['K','S']):
        counts=Counter(x[k] for x in rows)
        part=[x['codes'][2*j:2*j+2] for x in rows]
        for i,d in enumerate('xy'):
            v=[p[i] for p in part]
            out.update({k+d:sum(v)/(2*n),k+d+'_ok':v.count(2),k+d+'_tie':v.count(1)})
        out[k+'_avg']=sum(map(sum,part))/(4*n)
        out.update({k+'_'+key:counts[key] for key in ['both','reverse','a','b','tie']})
    out.update({k:sum(x['state']==k for x in rows) for k in 'HWXF'})
    out['mean']=float(sum(metric(x,'mean') for x in rows)/n)
    return out
