"""Second implementation of classification, selection of trigger and paired sampling errors."""
from fractions import Fraction as F
from collections import Counter
from math import sqrt,fsum

def reverse_item(v):
    z=[(x>0)-(x<0) for x in v]
    table={(1,-1):'both',(-1,1):'reverse',(1,1):'a',(-1,-1):'b'}
    k=table.get(tuple(z[:2]),'tie')
    s=table.get(tuple(z[2:]),'tie')
    ok=int(k==s=='both')
    x,y,m,n=v
    if ok:
        state='H'
    elif x<=y or m<=n:
        state='F'
    elif x>n and m>y:
        state='W'
    else:
        state='X'
    return dict(K=k,S=s,H=ok,state=state,codes=[1+z[0],1-z[1],1+z[2],1-z[3]])

def value(x,k):
    c=x['codes']
    if k=='mean':
        return sum(F(v,8) for v in reversed(c))
    return int(min({'S':c[2:],'K':c[:2],'H':c}[k])==2)

def check(row,a,b,z):
    n=len(a)
    assert n==row['n']==len(b)
    e=[F(a[i])-b[i] for i in reversed(range(n))]
    avg=sum(e)/n
    assert F(row['left_sum'])==sum(reversed(a)) and F(row['right_sum'])==sum(reversed(b))
    assert F(row['sum_diff'])==avg*n and F(row['sum_sq'])==sum(d**2 for d in e)
    assert [row[k] for k in ('up','down','same')]==[sum(d>0 for d in e),sum(d<0 for d in e),sum(not d for d in e)]
    se=100*sqrt(fsum(float((d-avg)**2) for d in e)/(n-1)/n)
    p=float(100*avg)
    for k,v in dict(se=se,delta=p,lower=p-z*se,upper=p+z*se).items():
        assert abs(row[k]-v)<=1e-8
    return p,se

def summarize(rows,out):
    n=len(rows)
    assert out['n']==n
    for i,k in enumerate('KS'):
        for j,d in enumerate('xy'):
            c=[r['codes'][i*2+j] for r in rows]
            assert out[k+d]==sum(c)/2/n and out[k+d+'_ok']==c.count(2) and out[k+d+'_tie']==c.count(1)
        assert out[k+'_avg']==(out[k+'x']+out[k+'y'])/2
        for tag in ('a','b','tie','both','reverse'):
            assert out[k+'_'+tag]==sum(q[k]==tag for q in rows)
    assert out['mean']==sum(value(x,'mean') for x in rows)/n
    assert all(out[k]==sum(x['state']==k for x in rows) for k in 'HWXF')

def decide(pairs,other,guard,decision):
    vals={k:m for k,(m,se) in pairs.items()}
    d=min(vals.values())
    lo=min(m-2.64*se for m,se in pairs.values())
    hi=min(m+2.64*se for m,se in pairs.values())
    assert all(abs(decision[k]-x)<=1e-8 for k,x in [('D',d),('lower',lo),('upper',hi)])
    assert set(decision['strongest'])=={k for k in vals if vals[k]==d}
    fail=[d<=0,not(d>=2 and lo>0 and vals['A']>=5),
          not(other['H']>0 and other['mean']>=0 and min(other['K'],guard)>=-2),True]
    assert decision['trigger']==fail.index(True)+2
