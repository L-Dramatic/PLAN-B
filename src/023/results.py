"""Primary evaluation on sealed per-student traces."""
from common import *
from statistics import median
import numpy as np

def average(xs):
    return math.fsum(xs)/len(xs)

def change(old,new):
    return (new-old)/old if old else (0 if new==0 else NA)

def judge(anycap,exact,delta,dl,pos,vd,nonworse,safe,gamma,gl,vg):
    if anycap<1 or exact<1:
        return 3
    if delta<1 or dl<=0 or pos<3 or vd<=0:
        return 4
    if nonworse<3 or not safe:
        return 5
    if gamma<F(1,2) or gl<=0 or vg<0:
        return 6
    return 7

def val(z,j,k,f='H'):
    r=z['obs'][j]
    if k!='U':
        return r[k][f]
    return (1-z['U'])*r['K2'][f]+z['U']*r['D'][f]

def rankbin(r):
    return str(r) if r<=4 else ('5-8' if r<=8 else '9+')

def combine(qs,observations):
    controls=Counter()
    for q,z in qs.items():
        z['obs']=[obs[q] for obs in observations]
        labels={}
        for obs in z['obs']:
            r=obs['rank']
            obs['group']=labels.setdefault(r,len(labels)+1)
            if z['domain']=='V':
                controls['V']+=obs['R']['H']
                controls['dual']+=z['both']*obs['R']['H']
    return controls

def repeat(data):
    for z in data:
        for j,s in enumerate(STUDENTS):
            obs=z['obs'][j]
            row={k:z[k] for k in ['domain','qid','band','both','quart','pair_id','role','E',*SW]}
            row.update(student=s,rank=rankbin(obs['rank']),winner_class=obs['group'])
            for k in RULES:
                if k!='Full':
                    row[k+'_k']=z['k'][k]
                if k not in ['U','Full']:
                    row.update({k+'_'+f:v for f,v in obs[k].items()})
            row['contribution']=obs['P23']['H']-obs['K2']['H']
            row['vs_Dm']=obs['P23']['H']-obs['Dm']['H']
            yield row

def pair_table(pairs,qs):
    records=[]
    for p in sorted(pairs,key=lambda p:p['pair_id']):
        x,y=qs[p['a']],qs[p['b']]
        row={k:p[k] for k in ['domain','pair_id','E','d2_ok','cost_ok','d4_ok',*SW]}
        row.update(a=x['qid'],b=y['qid'],g=0,l=0,w=0,disagreement=p['P23']-p['Dm'])
        for j in range(4):
            a,b=x['obs'][j],y['obs'][j]
            g=int(a['rank'] in (3,4))
            l=int(b['rank']==2)
            assert g==a['K4']['H']-a['K2']['H'] and l==b['K2']['H']-b['R']['H']
            w=g-l
            for field,v in [('g',g),('l',l),('w',w)]:
                row[field]+=v
                row[field+str(j)]=v
            for side,obs,k in [('a',a,'K4'),('b',b,'R')]:
                row[side+'J'+str(j)]=obs[k]['J']-obs['K2']['J']
                for rule in SW:
                    assert abs(val(x if side=='a' else y,j,rule,'J')-obs['K2']['J']-p[rule]*row[side+'J'+str(j)])<=1e-10
        records.append(row)
    return records

def cap(ws,m):
    return sum(max(0,x) for x in ws),sum(sorted(ws,reverse=True)[:m])

def decompose(tab,domain,allpairs,n):
    E=[r for r in allpairs if r['E']]
    m=sum(r['P23'] for r in E)
    for name,sign in [('best',1),('worst',-1)]:
        candidates=sorted((r for r in E if sign*r['w']>0),key=lambda r:(-abs(r['w']),r['pair_id']))
        for r in candidates[:5]:
            tab['examples'].append(dict(kind=name,**{k:r[k] for k in ['domain','pair_id','a','b','P23','Dm','g','l','w']}))
    for j,s in enumerate(STUDENTS+['mean']):
        suffix=str(j) if j<4 else ''
        scale=F(100,n*(1 if j<4 else 4))
        anycap,exact=cap([p['w'+suffix] for p in E],m)
        independent=sum(max(0,p['w'+str(i)]) for p in E for i in (range(4) if j==4 else [j]))
        tab['bounds'].append(dict(domain=domain,student=s,e=len(E),m=m,any_gain=scale*anycap,
            exact_gain=scale*exact,individual_gain=scale*independent))
        for name in ['E','P23','D','Dm','U','P_only','Dm_only','common','neither']:
            def prob(r):
                a,b=r['P23'],r['Dm']
                return {'P_only':a*(1-b),'Dm_only':b*(1-a),'common':a*b,'neither':(1-a)*(1-b)}.get(name,r.get(name))
            for sign in ['all','positive','zero','negative']:
                sel=[(r,prob(r)) for r in E if sign=='all' or sign==('positive' if r['w'+suffix]>0 else 'negative' if r['w'+suffix]<0 else 'zero')]
                g,l,w=[sum(p*r[k+suffix] for r,p in sel) for k in 'glw']
                assert g-l==w
                row=dict(domain=domain,student=s,subset=name,sign=sign,count=sum(p for r,p in sel),g=g,l=l,w=w,pp=scale*w,
                    aJ=math.fsum(p*r['aJ'+suffix] for r,p in sel) if j<4 else NA,
                    bJ=math.fsum(p*r['bJ'+suffix] for r,p in sel) if j<4 else NA)
                tab['decomposition'].append(row)

def stats(tab,d,x):
    n=len(x)
    score={}
    for k in RULES:
        scores=[]
        for j,s in enumerate(STUDENTS):
            pair=[(val(z,j,k),val(z,j,'K2')) for z in x]
            total=sum(a for a,b in pair)
            fixes=sum(a for a,b in pair if b==0)
            harms=sum(1-a for a,b in pair if b==1)
            scores.append(total)
            js=sorted(val(z,j,k,'J') for z in x)
            J=average(js)
            ref=average([val(z,j,'K2','J') for z in x])
            row=dict(domain=d,student=s,rule=k,N=n,hit=100*F(total,n),fix=fixes,harm=harms,delta=100*F(fixes-harms,n),
                J=J,J_delta=J-ref,relative=change(ref,J),nonworse=int(J<=ref),safe=int(F(J)<=F(11,10)*F(ref)),
                median=median(js) if k!='U' else NA,P90=js[math.ceil(.9*n)-1] if k!='U' else NA,
                P99=js[math.ceil(.99*n)-1] if k!='U' else NA)
            for f in ['near','strict','exact']:
                row[f]=F(100*sum(val(z,j,k,f) for z in x),n)
            if k in SW:
                dec=next(r for r in tab['decomposition'] if r['domain']==d and r['student']==s and r['subset']==k and r['sign']=='all')
                assert (fixes,harms)==(dec['g'],dec['l']) and abs(J-ref-(dec['aJ']+dec['bJ'])/n)<1e-10
            tab['students'].append(row)
        score[k]=F(sum(scores)*25,n)
        if k in ['R','K2','K4','K8','Full']:
            shared=0
            for z in x:
                votes=Counter(v['group'] for v in z['obs'] if v[k]['H'])
                shared+=max(votes.values(),default=0)
            tab['curve'].append(dict(domain=d,rule=k,hit=score[k],gain_R=score[k]-score['R'],shared=F(25*shared,n),votes=shared))
    best=max(score[k] for k in FIX)
    dec=next(r for r in tab['decomposition'] if r['domain']==d and r['student']=='mean' and r['subset']=='P23' and r['sign']=='all')
    result=dict(domain=d,N=n,**score,F='|'.join(k for k in FIX if score[k]==best),best=best,
        delta=score['P23']-score['K2'],gamma=score['P23']-best,fix=dec['g'],harm=dec['l'])
    for k in FIX:
        result['vs_'+k]=score['P23']-score[k]
    assert result['delta']==dec['pp']
    tab['summary'].append(result)

def strata(tab,d,x):
    for field,levels in [('band',BANDS),('both',[0,1]),('quart',[1,2,3,4])]:
        for level in levels:
            subset=[z for z in x if z[field]==level]
            for j,s in enumerate(STUDENTS+['mean']):
                records=[o for z in subset for o in (z['obs'] if j==4 else [z['obs'][j]])]
                size=len(records)
                row=dict(domain=d,field=field,level=level,student=s,N=len(subset),events=size)
                cnt=Counter(rankbin(r['rank']) for r in records)
                for k in RANKS:
                    row['rank_'+k]=cnt[k] if size else NA
                for k in ['R','K2','P23','K4']:
                    row[k]=F(100*sum(r[k]['H'] for r in records),size) if size else NA
                changes=Counter(r['P23']['H']-r['K2']['H'] for r in records)
                row.update(fix=changes[1] if size else NA,harm=changes[-1] if size else NA,
                           delta=row['P23']-row['K2'] if size else NA)
                tab['diagnostics'].append(row)

def bootstrap(x):
    pairs=defaultdict(list)
    singles={}
    for z in x:
        if z['role']=='single':
            singles[z['qid']]=[z]
        else:
            pairs[z['pair_id']].append(z)
    assert all(len(p)==2 for p in pairs.values())
    denom=next((z['U'].denominator for z in x if z['E']),1)
    # Integer scaled totals over each block, all students remain together.
    blocks=[np.array([[sum(val(z,j,k) for z in group[b] for j in range(4))*denom
                       for k in ['P23',*FIX]] for b in sorted(group)],dtype=np.int64) for group in [pairs,singles] if group]
    rng=np.random.Generator(np.random.PCG64(23023))
    record=[]
    for i in range(10000):
        common=np.zeros(5,dtype=np.int64)
        for u in blocks:
            size=len(u)
            draw=rng.integers(0,size,size=size,dtype=np.int64)
            common+=u[draw].sum(axis=0)
        record.append(dict(draw=i+1,delta=F(25*int(common[0]-common[1]),denom*len(x)),
                        gamma=F(25*int(common[0]-max(common[1:])),denom*len(x))))
    ci={}
    for key in ['delta','gamma']:
        t=sorted(v[key] for v in record)
        ci[key+'_low'],ci[key+'_high']=t[249],t[9749]
    return record,ci

def compute(qs,pairs):
    tab=defaultdict(list)
    data=sorted(qs.values(),key=lambda z:z['qid'])
    tab['repeat']=list(repeat(data))
    tab['pairs']=pair_table(pairs,qs)
    for d in 'CV':
        x=[z for z in data if z['domain']==d]
        decompose(tab,d,[r for r in tab['pairs'] if r['domain']==d],len(x))
        stats(tab,d,x)
        strata(tab,d,x)
        if d=='C':
            tab['bootstrap'],ci=bootstrap(x)
    c,v=tab['summary']
    b=next(r for r in tab['bounds'] if r['student']=='mean' and r['domain']=='C')
    students=[r for r in tab['students'] if r['domain']=='C' and r['rule']=='P23']
    conditions=dict(anycap=b['any_gain'],exact=b['exact_gain'],delta=c['delta'],dl=ci['delta_low'],
        pos=sum(r['delta']>0 for r in students),vd=v['delta'],nonworse=sum(r['nonworse'] for r in students),
        safe=int(all(r['safe'] for r in students)),gamma=c['gamma'],gl=ci['gamma_low'],vg=v['gamma'])
    tab['decision']=[dict(stage=judge(**conditions),**conditions,**ci)]
    return tab

def run():
    guard('B3')
    qs,pairs=load('allocation.bin')[-2:]
    controls=combine(qs,[load('B'+str(i)+'.bin')[2] for i in range(4)])
    assert controls==dict(V=16474,dual=2087)
    tab=compute(qs,pairs)
    assert len(tab['repeat'])==43588
    for k,values in tab.items():
        csvout(R/(k+'.csv'),values)
    check_a()
    manifest={p.name:dict(rows=sum(1 for _ in p.open('rb'))-1,bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(R.glob('*.csv'))}
    save(R/'manifest.json',manifest)
    save(P/'result.json',dict(controls=controls,manifest=sha(R/'manifest.json')))
    lock('result',['result.json'],'B3')
    print(tab['decision'])

def check_a():
    assert all(sha(R/k)==v for k,v in read(P/'A.json')['public'].items())
    assert sha(R/'anchors.csv')==read(P/'history.json')['anchor']
