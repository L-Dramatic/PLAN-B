"""Exact binary fractions. All contrasts are R minus P, clustered by exchanged pair."""
from fractions import Fraction as F
from collections import Counter
from math import sqrt
from itertools import product

STATES='HWXF'
METRICS='WJHXF'

def classify(d):
    a,b,c,e=d
    lo=max(b,e)
    hi=min(a,c)
    if lo<0<hi:
        state='H'
    elif lo<hi:
        state='W'
    elif a>b and c>e:
        state='X'
    else:
        state='F'
    right=min(min(x/2,2*x) for x in (a,c))
    left=max(max(y/2,2*y) for y in (b,e))
    tiny=min(abs(x) for x in [*d,hi-lo,a-b,c-e])<=F(1,100000)
    return dict(d=d,L=lo,U=hi,state=state,J=lo<hi,robust=state=='W' and right>left,
                scaled_U=right,scaled_L=left,near=tiny,signs=[(v>0)-(v<0) for v in d],
                internal=[a>b,c>e])

def main_record(scores):
    vals=[F.from_float(float.fromhex(s)) for s in scores]
    assert len(vals)==8
    return classify([a-b for a,b in zip(vals[::2],vals[1::2])])

def flag(r,k):
    return int(r['J'] if k=='J' else r['state']==k)

def contrast(groups,k):
    v=[]
    for g in groups:
        v.append(F(sum(flag(q['R'],k)-flag(q['P'],k) for q in g),2))
    n=len(groups)
    s=sum(v)
    t=sum(x*x for x in v)
    se=100*sqrt((t-s*s/n)/(n*(n-1)))
    delta=100*s/n
    freq=Counter(int(x*2) for x in v)
    return dict(metric=k,groups=n,sum_v=s,sum_v2=t,delta=delta,se=se,low=float(delta)-1.96*se,
                high=float(delta)+1.96*se,**{name:freq[j] for j,name in enumerate(('m2','m1','z','p1','p2'),-2)})

def directions(rows,offset):
    pairs=[q['R']['signs'][offset:offset+2] for q in rows]
    count=Counter(map(tuple,pairs))
    n=len(rows)
    x=sum(F(a+1,2) for a,b in pairs)/n
    y=sum(F(1-b,2) for a,b in pairs)/n
    return dict(view='K' if offset==0 else 'S',N=n,x=x,y=y,equal=(x+y)/2,
                strict=count[1,-1],reverse=count[-1,1],both_a=count[1,1],both_b=count[-1,-1],
                tie_x=sum(i==0 for i,j in pairs),tie_y=sum(j==0 for i,j in pairs),
                either_tie=sum(i*j==0 for i,j in pairs))

def counts(rows,k):
    return {s:sum(q[k]['state']==s for q in rows) for s in STATES}

def layers(rows):
    out=[]
    for layer in ('shorter','same','longer','close'):
        def member(q):
            a,b=q['lengths']
            return dict(shorter=a<b,same=a==b,longer=a>b,close=10*abs(a-b)<=max(a,b))[layer]
        group=list(filter(member,rows))
        n=len(group)
        states={k+s:v for k in 'RP' for s,v in counts(group,k).items()}
        delta=F(100*(states['RW']-states['PW']),n) if n else 'NA'
        out.append(dict(layer=layer,N=n,**states,delta=delta))
    return out

def stop(delta,low,j,robust):
    if delta<10 or low<=0:
        return 2
    if j<=0 or robust<=0:
        return 3
    return 4

def aggregate(groups):
    assert all(len(g)==2 for g in groups)
    rows=[q for g in groups for q in g]
    n=len(rows)
    stats=[contrast(groups,k) for k in METRICS]
    w,j,h=stats[:3]
    assert w['delta']==j['delta']-h['delta']
    states=[]
    for k in 'RP':
        cnt=counts(rows,k)
        robust=sum(q[k]['robust'] for q in rows)
        states.append(dict(condition=k,N=n,**cnt,J=cnt['H']+cnt['W'],robust_W=robust,
                 within_W=F(robust,cnt['W']) if cnt['W'] else 'NA',robust_all=F(robust,n),
                 near=sum(q[k]['near'] for q in rows)))
    moves=Counter((q['R']['state'],q['P']['state']) for q in rows)
    trans=[dict(R=a,**{b:moves[a,b] for b in STATES}) for a in STATES]
    directions_table=[directions(rows,i) for i in (0,2)]
    both=sum(q['R']['signs']==[-1,1,-1,1] for q in rows)
    any_wrong=sum(r['reverse'] for r in directions_table)-both
    robust_delta=100*(states[0]['robust_all']-states[1]['robust_all'])
    verdict=dict(execution_ok=1,W10=int(w['delta']>=10),low_positive=int(w['low']>0),
        J_positive=int(j['delta']>0),robust_positive=int(robust_delta>0),robust_delta=robust_delta,
        reverse_both=both,reverse_any=any_wrong,first=stop(w['delta'],w['low'],j['delta'],robust_delta))
    return dict(summary=stats,states=states,transition=trans,direction=directions_table,
                lengths=layers(rows),decision=[verdict])
