"""Frequency-first reconstruction, separate from primary analysis. Standard library only."""
from collections import Counter
from fractions import Fraction as F
from math import sqrt,fsum
from itertools import product

def alternate(g):
    a,b,c,d=g
    signs=[int(x>0)-int(x<0) for x in g]
    lookup={(1,-1):'both',(-1,1):'reverse',(1,1):'a',(-1,-1):'b'}
    k=int(min(a,-b)>0)
    s=int(min(c,-d)>0)
    codes=[1+signs[0],1-signs[1],1+signs[2],1-signs[3]]
    state={(0,0):'none',(1,0):'K',(0,1):'S',(1,1):'both'}[k,s]
    return dict(K=k,S=s,H=int(a>0>b and c>0>d),mean=sum(F(x,8) for x in reversed(codes)),
        state=state,types=[lookup.get(tuple(signs[:2]),'tie'),lookup.get(tuple(signs[2:]),'tie')],codes=codes)

def moment(freq):
    n=sum(freq.values())
    s=sum(F(d)*v for d,v in freq.items())
    q=sum(F(d)**2*v for d,v in freq.items())
    avg=s/n
    se=100*sqrt(fsum(float((d-avg)**2)*v for d,v in freq.items())/(n-1)/n)
    pp=float(avg*100)
    return dict(n=n,total=s,squares=q,pp=pp,se=se,lo=pp-1.96*se,hi=pp+1.96*se,zero=int(not se))

def compare(actual,ref):
    for k,v in ref.items():
        if isinstance(v,float):
            assert abs(float(actual[k])-v)<=1e-8,(k,actual[k],v)
        elif isinstance(v,str):
            assert actual[k]==v
        else:
            assert F(actual[k])==v,(k,actual[k],v)

def check_pair(x,y):
    cells=Counter(zip(reversed(x),reversed(y),strict=True))
    d=Counter()
    for (a,b),v in cells.items():
        d[a-b]+=v
    left=sum(a*v for (a,b),v in cells.items())
    right=sum(b*v for (a,b),v in cells.items())
    return dict(left=left,right=right,left_mean=F(left,len(x)),right_mean=F(right,len(y)),
        up=sum(v for a,v in d.items() if a>0),down=sum(v for a,v in d.items() if a<0),same=d[0],**moment(d))

def reconstruct(freq):
    n=sum(freq.values())
    assert n in (256,1024)
    names=('KK','KS','SK','SS')
    out=dict(n=n)
    for j,key in enumerate(names):
        out[key]=sum(x[j]*v for x,v in freq.items())
        out['M_'+key]=out[key]*100/n
    for key,bits in [('only_S',(0,1)),('only_K',(1,0)),('both',(1,1)),('neither',(0,0))]:
        out[key]=sum(v for x,v in freq.items() if (x[1],x[3])==bits)
    combos={'delta':(0,-1,0,1),'C':(1,0,-1,0),'I':(1,-1,-1,1),'G':(1,-1,0,0),'R':(1,0,0,-1)}
    stats={}
    for key,w in combos.items():
        bins=Counter()
        for x,count in freq.items():
            bins[sum(a*b for a,b in zip(w,x))]+=count
        stats[key]=moment(bins)
        out[key]=stats[key]['pp']
    out['ratio']=str(stats['delta']['total']/stats['G']['total']) if stats['G']['total']>0 else 'NA'
    out.update({k:stats['delta'][k] for k in ('lo','hi','se')})
    joint=Counter()
    h=Counter()
    for (a,b,c,d),v in freq.items():
        joint[c-a,d-b]+=v
        h[c*d-a*b]+=v
    return out,stats,joint,moment(h)

def decision(d,lo,positive,native,harms):
    return next(k for k,flag in enumerate((d<=0,not (d>=3 and lo>0 and positive>=3 and native>0),
        any(x< -2 for x in harms),True),2) if flag)
