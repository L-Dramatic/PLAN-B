"""Per-question exact credit and independent common-integer scoring."""
import math
from fractions import Fraction as F
from collections import Counter
from common import *
ARMS=('A','G','V','E','M','C','Cp')
PAIRS=(('C','A'),('C','E'),('C','M'),('C','G'),('Cp','A'))
NEAR=F(1,100000)

def stop(u,d,low,lead,wording):
    if u<2:
        return 2
    if d<2 or low<=0:
        return 3
    if not lead or wording<=0:
        return 4
    return 5

def exact(v):
    a,g,w,e=map(F,v)
    return dict(A=a,G=g,V=w,E=e,M=(a+e)/2,C=a-g,Cp=a-w)

def integer_margins(x,y):
    nums=[v.as_integer_ratio() for row in (x,y) for v in row]
    d=max(z[1] for z in nums)
    assert all(d%den==0 for _,den in nums)
    vals=[n*(d//den) for n,den in nums]
    a,g,v,e=[vals[i]-vals[4+i] for i in range(4)]
    return {k:F(z,2*d) for k,z in zip(ARMS,[2*a,2*g,2*v,2*e,a+e,2*(a-g),2*(a-v)])}

def unique_edges(pairs,n):
    out=[]
    seen=set()
    for u,v in pairs:
        assert u!=v and min(u,v)>=0 and max(u,v)<n and (v,u) not in seen
        if (u,v) not in seen:
            out.append((u,v))
            seen.add((u,v))
    assert out
    return out

def credit(x):
    return F(int(x>0)*2+int(x==0),2)

def score_group(scores,edges):
    values=list(map(exact,scores))
    rows=[]
    for u,v in edges:
        delta={k:values[u][k]-values[v][k] for k in ARMS}
        assert delta['C']==delta['A']-delta['G']
        independent=integer_margins(scores[u],scores[v])
        assert delta==independent
        c={k:credit(m) for k,m in delta.items()}
        z={k:F((m.numerator>0)-(m.numerator<0)+1,2) for k,m in independent.items()}
        assert c==z
        rows.append(dict(pair=(u,v),margins=delta,credit=c,second=z))
    mean={k:sum(row['credit'][k] for row in rows)/len(rows) for k in ARMS}
    second={k:sum(row['second'][k] for row in reversed(rows))/len(rows) for k in ARMS}
    assert mean==second
    return rows,mean,second

def compare(group,l,r):
    n=len(group)
    x=[q['mean'][l]-q['mean'][r] for q in group]
    s=sum(x)
    ss=sum(d*d for d in x)
    gain=sum((max(d,0) for d in x),F(0))
    loss=sum((max(-d,0) for d in x),F(0))
    assert s==gain-loss
    se=100*math.sqrt((ss-s*s/n)/(n*(n-1)))
    delta=100*s/n
    z=[q['second'][l]-q['second'][r] for q in reversed(group)]
    assert x==z[::-1]
    se2=100*math.sqrt(math.fsum((float(d)-float(sum(z)/n))**2 for d in z)/n/(n-1))
    err=max(abs(se2-se),abs(math.fsum(map(float,z))*100/n-float(delta)))
    assert err<=1e-8
    return dict(left=l,right=r,N=n,left_sum=sum(q['mean'][l] for q in group),
                right_sum=sum(q['mean'][r] for q in group),sum_d=s,sum_d2=ss,
                up=sum(d>0 for d in x),down=sum(d<0 for d in x),flat=x.count(0),gain=gain,loss=loss,
                U=100*gain/n,H=100*loss/n,delta=delta,se=se,low=float(delta)-1.96*se,
                high=float(delta)+1.96*se,check_error=err)

def aggregate(group):
    n=len(group)
    assert 120<=n<=160
    summary=[compare(group,l,r) for l,r in PAIRS]
    base=summary[0]
    totals={k:sum(q['mean'][k] for q in group) for k in ARMS}
    controls='GEM'
    best=max(totals[k] for k in controls)
    lead=totals['C']>best
    wording=totals['Cp']-totals['A']
    first=stop(base['U'],base['delta'],base['low'],lead,wording)
    other={k:sum(q['second'][k] for q in group) for k in ARMS}
    assert totals==other
    z=[q['second']['C']-q['second']['A'] for q in group]
    low=float(sum(z)/n)-1.96*math.sqrt(sum(float(u-sum(z)/n)**2 for u in z)/(n*(n-1)))
    tests=[100*sum(u for u in z if u>0)>=2*n,100*sum(z)>=2*n and low>0,
           all(other['C']>other[k] for k in 'EGM') and other['Cp']>other['A']]
    assert next((i for i,t in enumerate(tests,2) if not t),5)==first
    verdict=dict(execution_ok=1,U_pass=int(base['U']>=2),delta_pass=int(base['delta']>=2),
                 low_pass=int(base['low']>0),best='|'.join(k for k in controls if totals[k]==best),
                 best_sum=best,lead=int(lead),Cp_delta=100*wording/n,wording_pass=int(wording>0),first=first)
    diag=[]
    def add(kind,arm,name,v):
        diag.append(dict(group=kind,arm=arm,metric=name,value=v))
    all_edges=[e for q in group for e in q['edges']]
    add('all','all','edges',len(all_edges))
    for k in ARMS:
        strict=F(0)
        metric=0.
        sensitive=F(0)
        for q in group:
            edges=q['edges']
            margins=[e['margins'][k] for e in edges]
            w=sum(d>0 for d in margins)
            loss=sum(d<0 for d in margins)
            strict+=F(w,len(edges))
            metric+=(w-loss)/max(1,math.sqrt((w+loss)*len(edges)))
            sensitive+=sum(F(1,2) if abs(d)<=NEAR else credit(d) for d in margins)/len(edges)
        ties=sum(e['margins'][k]==0 for e in all_edges)
        add('arm',k,'mean',totals[k]/n)
        add('arm',k,'ties',ties)
        add('arm',k,'tie_rate',F(ties,len(all_edges)))
        add('arm',k,'strict',strict/n)
        add('arm',k,'normalized',metric/n)
        add('arm',k,'near',sum(abs(e['margins'][k])<=NEAR for e in all_edges))
        add('arm',k,'near_as_tie',sensitive/n)
    moves=Counter((e['credit']['A'],e['credit']['C']) for e in all_edges)
    for i,a in enumerate(('loss','tie','win')):
        for j,b in enumerate(('loss','tie','win')):
            add('transition',a,b,moves[F(i,2),F(j,2)])
    for layer,cats in [('labels',['one','multiple']),('length',['longer','same','shorter'])]:
        for category in cats:
            sets=[[e for e in q['edges'] if e[layer]==category] for q in group]
            sets=[seq for seq in sets if seq]
            add(layer,category,'questions',len(sets))
            add(layer,category,'edges',sum(map(len,sets)))
            for k in ARMS:
                avg=sum(sum(e['credit'][k] for e in seq)/len(seq) for seq in sets)
                add(layer,category,k,avg/len(sets) if sets else 'NA')
    losses=[max(q['mean']['A']-q['mean']['C'],0) for q in group]
    add('concentration','C','loss_HHI',sum(v*v for v in losses)/sum(losses)**2 if sum(losses) else 'NA')
    return summary,diag,verdict
