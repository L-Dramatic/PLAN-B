"""Scoring only after both blind calculations and mappings are locked."""
from fractions import Fraction as F
from collections import Counter,defaultdict
from math import sqrt,fsum
from source import EXPECTED

BASE=('L','Q','W','LQ','LW','QW','B')
CORE=[('P','R'),('R','L'),('P','L'),('P','B'),('R','LQ'),('p_target','R')]
EXTRA=[('P',k) for k in BASE if k not in ('L','B')]
COST=dict(L=1,Q=1,W=1,LQ=2,LW=2,QW=2,R=3,B=3,P=3,p_target=3)

def gate(u,delta,low,pos,lead):
    if u<1:
        return 2
    if delta<1 or low<=0:
        return 3
    if pos<3 or not lead:
        return 4
    return 5

def unpack(z,order):
    return dict(w={k:sorted(order[j] for j in winners) for k,winners in z['w'].items()},
                edges=sorted((order[i],order[j]) for i,j in z['edges']),
                **{k:[z[k][order.index(i)] for i in range(4)] for k in ['p432','b54','r']})

def credit(winners,target):
    return F(int(target in winners),len(winners))

def evaluate(z,order,z2,inv):
    v=unpack(z,order)
    assert inv==[order.index(i) for i in range(4)]
    assert v==unpack(z2,order)
    w=v['w']
    s={k:credit(win,0) for k,win in w.items()}
    s['p_target']=F(v['p432'][0],432)
    t={k:sum((F(i==inv[0],len(win)) for i in win),F(0)) for k,win in z2['w'].items()}
    t['p_target']=F(z2['p432'][inv[0]],432)
    assert s==t
    a,l,f=s['R'],s['L'],s['P']
    dominated=any(j==0 for _,j in v['edges'])
    if dominated:
        assert a==f==0
    common=w['L']==w['Q']==w['W'] and len(w['L'])==1
    high=v['p432'].count(max(v['p432']))
    flip=w['P']!=w['R']
    swap=flip and len(w['P'])==len(w['R'])==1
    restored=max(F(0),min(l-a,f-a))
    erased=max(F(0),min(a-l,a-f))
    flags=dict(restored=restored,erased=erased,net_recovery=restored-erased,
               restored_items=int(restored>0),erased_items=int(erased>0),
               dominated=int(dominated),same_champion=int(common),same_wrong=int(common and w['L']!=[0]),
               dominated_other=int(dominated and not common),changed=int(flip),swap=int(swap),
               tie_change=int(flip and not swap),nested_tie=int(set(w['P'])<set(w['R']) or set(w['R'])<set(w['P'])),
               changed_flat=int(flip and f==a),p_top_tie=int(high>1),r_resolved=int(high>len(w['P'])),
               final_tie_P=int(len(w['P'])>1),final_tie_R=int(len(w['R'])>1),
               h_only=int(s['p_target']!=a and not flip),flip_h_zero=int(flip and s['p_target']==a))
    return dict(original=v,s=s,t=t,flags=flags,h=s['p_target']-a,d=f-a)

def pair(data,left,right):
    n=len(data)
    groups=defaultdict(list)
    diffs=[]
    for e in data:
        d=e['s'][left]-e['s'][right]
        diffs.append(d)
        groups[e['cluster']].append(d)
    g=len(groups)
    assert g>1
    m=[(len(a),sum(a)) for a in groups.values()]
    s=sum(diffs)
    ss=sum(x*x for x in diffs)
    gain=sum((max(x,0) for x in diffs),F(0))
    loss=sum((max(-x,0) for x in diffs),F(0))
    assert gain-loss==s
    b=s/n
    se=100/n*sqrt(F(g,g-1)*sum((d-size*b)**2 for size,d in m))
    rs=100*sqrt((ss-s*s/n)/(n*(n-1)))
    return dict(left=left,right=right,left_columns=COST[left],right_columns=COST[right],N=n,G=g,
                left_total=sum(e['s'][left] for e in data),right_total=sum(e['s'][right] for e in data),
                up=sum(x>0 for x in diffs),down=sum(x<0 for x in diffs),flat=diffs.count(0),
                gain=gain,loss=loss,sum_d=s,sum_d2=ss,D2=sum(d*d for size,d in m),
                nD=sum(size*d for size,d in m),n2=sum(size**2 for size,d in m),
                delta=b*100,U=100*gain/n,H=100*loss/n,se=se,low=float(b*100)-1.96*se,
                high=float(b*100)+1.96*se,row_se=rs,row_low=float(b*100)-1.96*rs,row_high=float(b*100)+1.96*rs)

def check_pair(data,m):
    left,right=m['left'],m['right']
    a=[z['t'][left] for z in data]
    b=[z['t'][right] for z in data]
    x=[l-r for l,r in zip(a,b)]
    sizes=Counter(z['cluster'] for z in data)
    totals=defaultdict(F)
    for z,d in zip(data,x):
        totals[z['cluster']]+=d
    n=len(x)
    g=len(sizes)
    h=sum(x)/n
    pos=sum(d for d in x if d>0)
    neg=-sum(d for d in x if d<0)
    values=dict(N=n,G=g,left_total=sum(a),right_total=sum(b),up=sum(u>v for u,v in zip(a,b)),
                down=sum(u<v for u,v in zip(a,b)),flat=sum(u==v for u,v in zip(a,b)),
                gain=pos,loss=neg,sum_d=sum(a)-sum(b),sum_d2=sum(v**2 for v in x),
                D2=sum(u**2 for u in totals.values()),nD=sum(sizes[k]*totals[k] for k in sizes),
                n2=sum(v*v for v in sizes.values()),delta=100*h,U=F(100*pos,n),H=F(100*neg,n))
    assert all(m[k]==v for k,v in values.items())
    se=100*sqrt(g/(g-1)*fsum(float((totals[k]-sizes[k]*h)/n)**2 for k in sizes))
    rs=100*sqrt(fsum(float(t-h)**2 for t in x)/n/(n-1))
    errors=[abs(m[key]-z) for key,z in [('se',se),('row_se',rs),('low',float(100*h)-1.96*se),
                                        ('high',float(100*h)+1.96*se),('row_low',float(100*h)-1.96*rs),
                                        ('row_high',float(100*h)+1.96*rs)]]
    assert max(errors)<=1e-8
    return max(errors)

def summarize(rows):
    out=[]
    diag=[]
    maxerr=0
    positive=0
    for name in ['all',*EXPECTED]:
        data=[e for e in rows if name=='all' or e['subset']==name]
        if name!='all':
            assert [len(data),*[sum(e['s'][k] for e in data) for k in 'LQWR']]==list(EXPECTED[name])
            positive+=sum(e['d'] for e in data)>0
        sums=Counter()
        for e in data:
            sums.update(e['flags'])
        assert sums['changed']==sums['swap']+sums['tie_change']
        assert sums['dominated']==sums['same_wrong']+sums['dominated_other']
        diag.append(dict(subset=name,N=len(data),**sums))
        for left,right in CORE+(EXTRA if name=='all' else []):
            m=pair(data,left,right)
            maxerr=max(maxerr,check_pair(data,m))
            out.append(dict(subset=name,**m))
    main,rl=out[:2]
    assert main['N']==1763 and main['G']==1762 and main['right_total']==1578
    assert rl['up']>=24 and rl['down']>=18 and rl['sum_d']==6
    assert [m['sum_d'] for m in out if m['left']=='R' and m['right']=='L' and m['subset']!='all']==[9,0,7,-13,3]
    assert diag[0]['dominated']==73
    assert diag[0]['changed']==main['up']+main['down']+diag[0]['changed_flat']
    base={k:sum(e['s'][k] for e in rows) for k in BASE}
    best=max(base.values())
    lead=main['left_total']>best
    first=gate(main['U'],main['delta'],main['low'],positive,lead)
    # Independent checks from the second channel's exact credits.
    sec=defaultdict(F)
    res=defaultdict(F)
    gain=restore=erase=0
    for e in rows:
        t=e['t']
        diff=t['P']-t['R']
        sec[e['subset']]+=diff
        if diff>0:
            gain+=diff
            if t['L']>t['R']:
                restore+=min(t['P'],t['L'])-t['R']
        if diff<0 and t['L']<t['R']:
            erase+=t['R']-max(t['P'],t['L'])
        for k,v in t.items():
            res[k]+=v
    assert restore==diag[0]['restored'] and erase==diag[0]['erased']
    assert sum(v>0 for v in sec.values())==positive
    n=len(rows)
    mu=sum(sec.values())/n
    grouped=defaultdict(F)
    for e in rows:
        grouped[e['cluster']]+=e['t']['P']-e['t']['R']-mu
    g=len(grouped)
    low=float(mu)-1.96*sqrt(g/(g-1)*fsum(float(v)**2 for v in grouped.values()))/n
    tests=[100*gain>=n,100*sum(sec.values())>=n and low>0,positive>=3 and all(res['P']>res[k] for k in BASE)]
    assert next((i+2 for i,v in enumerate(tests) if not v),5)==first
    verdict=dict(execution_ok=1,U_pass=int(main['U']>=1),delta_pass=int(main['delta']>=1),
                 low_pass=int(main['low']>0),positive=positive,direction_pass=int(positive>=3),
                 best='|'.join(k for k in BASE if base[k]==best),best_total=best,lead=int(lead),
                 P_minus_028_best=res['P']-1578,first=first)
    return out,diag,verdict,maxerr
