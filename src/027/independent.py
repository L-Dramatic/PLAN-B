"""Candidate weights and two-pass variance; no calls to primary selection/statistics."""
from base import *

def by_score(items):
    return max(items,key=lambda z:(z['score'],-z['step'],-z['line']))

def check_question(rows,v,arms,detail):
    plus=by_score([z for z in rows if z['label']])
    assert detail['positive']==(plus['step'],plus['line'])
    neg=[r for r in rows if not r['label']]
    keep=[r for r in neg if r['native']<3072 and (r['distinct'] is None or r['distinct']>=125)]
    elected=by_score(keep or neg)
    assert len(keep)==v['C'] and len(neg)==v['A']
    assert elected['rank']==detail['teacherA'] and set(detail['C_ranks'])=={r['rank'] for r in keep}
    pool=keep or [elected]
    def y(x,k='main'):
        return int(bool(x['full_spans']) and not x[k]['spans'])
    def gap(group,k='main'):
        if not group:
            return 0
        leader=y(by_score(group),k)
        return math.fsum((leader-y(r,k))/len(group) for r in group)
    chosen=y(elected)
    uniform=math.fsum(y(r)/len(pool) for r in pool)
    limit=math.fsum((1-y(r))/len(pool) for r in pool) if any(map(y,pool)) else 0
    m=int(len(set(map(y,pool)))==2)
    bad=any(r['mismatch'] for r in pool)
    b=[r for r in keep if r['full_spans']]
    d=gap(pool)
    dm=0 if bad else d
    db=gap(b)
    ds=gap(pool,'small') if plus['p']<1024 else 0
    affected=chosen*int(len(keep)>0)
    fits=[r for r in keep if r['full_spans'] and r['j']<=2048] if affected else []
    alt=by_score(fits) if fits else None
    rr=1+sum(by_score([r,alt]) is r and r is not alt for r in keep) if alt else None
    assert rr==detail['repairC']
    overflow=sum(bool(r['main']['spans']) and r['main']['tokens']<r['r'] for r in keep)*affected
    for k,a in dict(M=m,K=m*chosen,L0=affected,R0=int(bool(fits)),J0=int(affected and not fits),
                    third=int(bool(rr) and rr<=3),overflow=overflow,boxed=len(b),small=int(plus['p']<1024),
                    zeroed=int(bad),empty=int(not keep),single=int(len(keep)==1)).items():
        assert v[k]==a
    for k,a in dict(limit=limit,db=db,dm=dm,d=d,ds=ds).items():
        assert abs(a-float(v[k]))<1e-13
    for key,g in [('TC',[elected]),('UC',pool),('TA',[by_score(neg)]),('UA',neg)]:
        for field,calc in [('Y',y),('O',lambda x:bool(x['raw_spans'])),('B',lambda x:bool(x['full_spans'])),
                           ('V',lambda x:bool(x['main']['spans']))]:
            assert abs(float(arms[key][field])-math.fsum(calc(x)/len(g) for x in g))<1e-13
    return dict(d=d,db=db,dm=dm,ds=ds,TC=chosen,UC=uniform,limit=limit,L0=affected,
                R0=int(bool(fits)),M=m,K=m*chosen,N1024=int(plus['p']<1024))

def verify_totals(data,main,decision):
    n=len(data)
    assert n==main['N']==10378
    def total(k):
        return math.fsum(z[k] for z in data)
    for k in ['M','K','L0','R0','TC','N1024']:
        assert total(k)==main[k]
    s=total('d')
    mu=s/n
    sd=math.sqrt(math.fsum((z['d']-mu)**2 for z in data)/(n-1))
    se=100*sd/math.sqrt(n)
    delta=mu*100
    low=delta-1.96*se
    left=total('L0')-total('R0')
    assert left==main['J0']
    v=dict(sum_d=s,sum_d2=math.fsum(z['d']**2 for z in data),delta=delta,se=se,low=low,high=delta+1.96*se,
           UC=total('UC'),sum_limit=total('limit'),upper=total('limit')/n*100,match=100*total('dm')/n,
           boxed=100*total('db')/n,residual_pct=100*left/n)
    if total('N1024'):
        v['delta1024']=total('ds')*100/total('N1024')
    errors={k:abs(x-main[k]) for k,x in v.items()}
    assert max(errors.values())<=1e-8
    conditions=[(2,total('limit')<n*.02),(2,s<n*.02),(3,low<=0),(3,total('dm')<=0),
                (3,total('db')<=0),(4,100*left<n)]
    first=next((k for k,stop in conditions if stop),5)
    assert decision['first']==first
    return dict(paired=n,independent=v,max_abs_error=max(errors.values()),first=first)
