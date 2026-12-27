"""Post-lock credit, exact sums, comparisons and checked decision."""
import math
from fractions import Fraction as F
from collections import Counter,defaultdict

SIMPLE=('L','Q','W','raw','global','Borda')
CONTRASTS=[('F',k) for k in ('A',*SIMPLE)]+[('zeroF','zeroA'),('LQF','LQA')]

def credit(win,target):
    assert len(win)>0
    return F(int(target in win),len(win))

def gate(upper,delta,lower,positive,lead):
    if upper<1:
        return 2
    if delta<1 or lower<=0:
        return 3
    if positive<3 or not lead:
        return 4
    return 5

def moments(pairs):
    by=defaultdict(list)
    ds=[]
    for prompt,a,b in pairs:
        by[prompt].append(a-b)
        ds.append(a-b)
    n=len(ds)
    g=len(by)
    assert g>1
    s=sum(ds,F(0))
    ss=sum(x*x for x in ds)
    u=sum(max(x,F(0)) for x in ds)
    loss=sum(max(-x,F(0)) for x in ds)
    assert u-loss==s
    mu=s/n
    groups=[(sum(v),len(v)) for v in by.values()]
    d2=sum(d*d for d,k in groups)
    nd=sum(k*d for d,k in groups)
    n2=sum(k*k for d,k in groups)
    se=100*math.sqrt(F(g,g-1)*sum((d-k*mu)**2 for d,k in groups)/n**2)
    row_se=100*math.sqrt((ss-s*s/n)/(n*(n-1)))
    delta=100*mu
    return dict(N=n,G=g,left_total=sum(z[1] for z in pairs),right_total=sum(z[2] for z in pairs),
                up=sum(x>0 for x in ds),down=sum(x<0 for x in ds),flat=ds.count(0),gain=u,loss=loss,
                sum_d=s,sum_d2=ss,D2=d2,nD=nd,n2=n2,delta=delta,U=100*u/n,H_minus=100*loss/n,
                se=se,low=float(delta)-1.96*se,high=float(delta)+1.96*se,row_se=row_se,
                row_low=float(delta)-1.96*row_se,row_high=float(delta)+1.96*row_se)

def verify_moments(rows,l,r,expect):
    # Rebuild independent inputs, cluster residuals and sample variance in two passes.
    nc=Counter(e['p'] for e in rows)
    dc=defaultdict(F)
    diff=[]
    for e in rows:
        x=e['other'][l]-e['other'][r]
        diff.append(x)
        dc[e['p']]+=x
    n=len(rows)
    b=sum(diff)/n
    tests=dict(G=len(nc),N=n,sum_d=sum(dc.values()),sum_d2=sum(x**2 for x in diff),
               D2=sum(x**2 for x in dc.values()),nD=sum(nc[g]*dc[g] for g in dc),n2=sum(v*v for v in nc.values()),
               gain=sum(x for x in diff if x>0),loss=-sum(x for x in diff if x<0),
               left_total=sum(e['other'][l] for e in rows),right_total=sum(e['other'][r] for e in rows),
               up=sum(x>0 for x in diff),down=sum(x<0 for x in diff),flat=sum(not x for x in diff))
    assert all(expect[k]==v for k,v in tests.items())
    g=len(dc)
    se=100/n*math.sqrt(g/(g-1)*math.fsum(float(dc[k]-b*nc[k])**2 for k in dc))
    rs=100/math.sqrt(n)*math.sqrt(math.fsum(float(x-b)**2 for x in diff)/(n-1))
    error=max(abs(se-expect['se']),abs(rs-expect['row_se']),abs(float(b)*100-float(expect['delta'])),
              abs(float(b)*100-1.96*se-expect['low']))
    assert error<=1e-8
    return error

def diagnose(items):
    d=Counter()
    for row in items:
        wins=row['wins']
        a,f=wins['A'],wins['F']
        scores=row['scores']
        d['front'+str(len(row['front']))]+=1
        d['target_dominated']+=row['dominated']
        if row['dominated']:
            assert scores['A']==scores['F']==0
        d['winner_change']+=a!=f
        d['changed_flat']+=a!=f and scores['A']==scores['F']
        d['unique_swap']+=a!=f and len(a)==len(f)==1
        d['tie_involved']+=a!=f and max(len(a),len(f))>1
        d['tie_only_nested']+=set(a)<set(f) or set(f)<set(a)
        for k in ('A','F','zeroA','zeroF','LQA','LQF','global'):
            d['ties_'+k]+=len(wins[k])>1
            d['near_'+k]+=row['near'][k]
        for k in ('A','F'):
            d['zero_changed_'+k]+=wins[k]!=wins['zero'+k]
            d['zero_tie_status_'+k]+=(len(wins[k])>1)!=(len(wins['zero'+k])>1)
        for k in ('zero','LQ'):
            d[k+'_flips']+=wins[k+'A']!=wins[k+'F']
        omits=[k for k in wins if k.startswith('omit')]
        d['can_remove']+=bool(omits)
        d['any_flip']+=any(wins[k]!=a for k in omits)
        impacts=[abs(scores[k]-scores['A']) for k in omits]
        biggest=max(impacts,default=F(0))
        d['any_score_change']+=biggest!=0
        d['sum_max_abs_credit']+=biggest
        d['max_abs_credit']=max(d['max_abs_credit'],biggest)
        d['max_changed_members']=max([d['max_changed_members']]+[len(set(a)^set(wins[k])) for k in omits])
    assert d['winner_change']==d['unique_swap']+d['tie_involved']
    return d

def summarize(rows,anchors):
    assert len(rows)==1763
    summary=[]
    err=0
    diags=[]
    directions=[]
    for subset in ['all',*anchors]:
        items=[e for e in rows if subset=='all' or e['subset']==subset]
        assert len(items)==(1763 if subset=='all' else anchors[subset][0])
        if subset!='all':
            assert [sum(e['scores'][k] for e in items) for k in SIMPLE[:3]]==list(anchors[subset][1:])
        for l,r in CONTRASTS:
            m=moments([(e['p'],e['scores'][l],e['scores'][r]) for e in items])
            err=max(err,verify_moments(items,l,r,m))
            summary.append(dict(subset=subset,left=l,right=r,contribution=100*m['sum_d']/1763,**m))
            if subset!='all' and (l,r)==('F','A'):
                directions.append(m['delta']>0)
        diags.append(dict(subset=subset,**diagnose(items)))
    main=summary[0]
    assert diags[0]['winner_change']==main['up']+main['down']+diags[0]['changed_flat']
    totals={z['right']:z['right_total'] for z in summary if z['subset']=='all' and z['right'] in SIMPLE}
    best=max(totals.values())
    pos=sum(directions)
    lead=main['left_total']>best
    stage=gate(main['U'],main['delta'],main['low'],pos,lead)
    # Separate decision from the other channel's per-question credit, including cluster CI.
    diffs=[x['other']['F']-x['other']['A'] for x in rows]
    mean=sum(diffs)/len(rows)
    by_prompt=defaultdict(F)
    by_part=defaultdict(F)
    for x,v in zip(rows,diffs):
        by_part[x['subset']]+=v
        by_prompt[x['p']]+=v-mean
    G=len(by_prompt)
    below=mean<=1.96*math.sqrt(G/(G-1)*math.fsum(float(x*x) for x in by_prompt.values()))/len(rows)
    ok=[100*sum(z for z in diffs if z>0)>=len(rows),mean>=F(1,100) and not below,
        sum(v>0 for v in by_part.values())>=3 and all(sum(e['other']['F']-e['other'][k] for e in rows)>0 for k in SIMPLE)]
    assert stage==next((j+2 for j,x in enumerate(ok) if not x),5)
    return summary,diags,dict(execution_ok=1,upper_pass=int(main['U']>=1),delta_pass=int(main['delta']>=1),
                              lower_pass=int(main['low']>0),positive=pos,direction_pass=int(pos>=3),
                              best='|'.join(k for k in SIMPLE if totals[k]==best),best_total=best,
                              lead=int(lead),first=stage),err
