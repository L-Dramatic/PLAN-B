"""Evaluation on sealed outputs. No planning functions."""
from common import *
from statistics import median
import numpy as np

def ratio(new,old):
    return (new-old)/old if old else (0 if not new else NA)

def cap(t,s):
    return min(t,(t+s)//2)

def dynamic(ranks):
    # balance = upgrades minus downgrades. Keep every reachable exchange count
    # via the number used at each side, including rank-four donors.
    dp={(0,0):0}
    maxpairs=len(ranks)//2
    for r in ranks:
        nxt=dp.copy()
        for (up,down),w in dp.items():
            if up<maxpairs:
                a=(up+1,down)
                nxt[a]=max(nxt.get(a,-1000),w+(r==4))
            if down<maxpairs:
                b=(up,down+1)
                nxt[b]=max(nxt.get(b,-1000),w-(r==3))
        dp=nxt
    return max(dp[k,k] for k in range(maxpairs+1))

def gate(space,delta,lo,positive,vd,nonworse,safe,vsafe,gamma,gl,vg,own,il,vi):
    if space<1:
        return 2
    if delta<1 or lo<=0 or positive<3 or vd<=0:
        return 3
    if nonworse<3 or not safe or not vsafe:
        return 4
    if gamma<F(1,2) or gl<=0 or vg<0:
        return 5
    if own<=0 or il<=0 or vi<=0:
        return 6
    return 7

def cross(q,j,obs,plans):
    # Target j uses its own permitted prefix under each owner's fixed depth.
    return [obs[j][q]['K'+str(max(2,p['P24'][0][q]))] for p in plans]

def prepare(items,obs,plans,flags):
    domains=defaultdict(list)
    for q,z in sorted(items.items()):
        for j,s in enumerate(STUDENTS):
            r=obs[j][q]
            a=cross(q,j,obs,plans)
            assert a[j]==r['P24']
            off=[x for i,x in enumerate(a) if i!=j]
            r['X']={k:(math.fsum(v[k] for v in off)/3 if k=='J' else F(sum(v[k] for v in off),3)) for k in a[0]}
            for i,v in enumerate(a):
                r['owner'+str(i)]=v
            r.update(qid=q,batch_id=z['batch_id'],domain=z['domain'],student=s,band=z['band'],quart=z['quart'],f=flags[j][q])
            domains[z['domain']].append(r)
    return domains

def repeat(rows,plans):
    for v in rows:
        j=STUDENTS.index(v['student'])
        row={k:v[k] for k in ['domain','batch_id','qid','student','band','quart','f']}
        row['rank']=str(v['rank']) if v['rank']<=4 else '5+'
        for k in RULES:
            if k!='Full':
                row[k+'_k']=plans[j][k][0][v['qid']]
                if k in ['K2','K3','K4']:
                    row.update({k+'_'+f:x for f,x in v[k].items()})
        row.update(fix=int(v['P24']['H']>v['K3']['H']),harm=int(v['P24']['H']<v['K3']['H']))
        yield row

def stats(d,s,k,rows):
    n=len(rows)
    x=[v[k] for v in rows]
    js=sorted(v['J'] for v in x)
    ref=math.fsum(v['K3']['J'] for v in rows)/n
    avg=math.fsum(js)/n
    gain=[v[k]['H']-v['K3']['H'] for v in rows]
    out=dict(domain=d,student=s,rule=k,N=n,hit=F(100*sum(v['H'] for v in x),n),
        fix=sum(max(0,g) for g in gain),harm=sum(max(0,-g) for g in gain),delta=F(100*sum(gain),n),
        J=avg,J_change=avg-ref,relative=ratio(avg,ref),nonworse=int(avg<=ref),safe=int(10*F(avg)<=11*F(ref)))
    for f in ['strict','near','exact']:
        out[f]=F(100*sum(v[f] for v in x),n)
    for name,value in zip(['median','P90','P99','maximum'],[median(js),js[(9*n-1)//10],js[(99*n-1)//100],js[-1]]):
        out[name]=NA if k=='X' else value
    return out

def counts(rows):
    return {k:sum(v[k]['H'] for v in rows) for k in RULES+['X']}

def overall(h,n):
    rates={k:F(25*x,n) for k,x in h.items()}
    best=max(rates[k] for k in FIX)
    return dict(N=n,**rates,F='|'.join(k for k in FIX if rates[k]==best),best=best,delta=rates['P24']-rates['K3'],
        gamma=rates['P24']-best,I=rates['P24']-rates['X'])

def summarize(tab,d,rows):
    n=len(rows)//4
    h=counts(rows)
    summary=overall(h,n)
    tab['summary'].append(dict(domain=d,**summary))
    assert h['K3']==(12559 if d=='C' else 24748)
    old=Path('reports/023/students.csv')
    assert sha(old)=='b58eeff2d06b6c4e207f57a84f0cdc4caa90a437fe7ecd53c81cdfbc40423140'
    with old.open(encoding='utf8') as f:
        anchors={(r['domain'],r['student'],r['rule']):r for r in csv.DictReader(f)}
    groups=defaultdict(list)
    for r in rows:
        groups[r['batch_id']].append(r)
    for j,s in enumerate(STUDENTS):
        part=[r for r in rows if r['student']==s]
        for k in RULES+['X']:
            v=stats(d,s,k,part)
            if k in ('K2','K4'):
                anchor=anchors[d,s,k]
                assert v['hit']==F(anchor['hit']) and abs(v['J']-float(anchor['J']))<=1e-10
            tab['students'].append(v)
        for i,owner in enumerate(STUDENTS):
            row=stats(d,s,'owner'+str(i),part)
            row.update(owner=owner,diagonal=int(i==j))
            tab['cross'].append(row)
    bounds=Counter()
    for bid,block in sorted(groups.items()):
        info=overall(counts(block),len(block)//4)
        tab['blocks'].append(dict(domain=d,batch_id=bid,**info))
        for j,s in enumerate(STUDENTS):
            part=[v for v in block if v['student']==s]
            ranks=[v['rank'] for v in part if v['quart']!=NA]
            t=ranks.count(4)
            m=len(ranks)-t-ranks.count(3)
            bound=cap(t,m)
            assert bound==dynamic(ranks)
            for k in ['P24',*FIX,'X']:
                assert sum(v[k]['H']-v['K3']['H'] for v in part)<=bound
            tab['bounds'].append(dict(domain=d,batch_id=bid,student=s,N=len(part),n4=len(ranks),t=t,s=m,
                upper=bound,pp=F(100*bound,len(part))))
            bounds[s]+=bound
            for i,owner in enumerate(STUDENTS):
                k='owner'+str(i)
                tab['cross_blocks'].append(dict(domain=d,batch_id=bid,student=s,owner=owner,N=len(part),
                    hits=sum(v[k]['H'] for v in part),own_minus_borrowed=sum(v['P24']['H']-v[k]['H'] for v in part),
                    loss_sum=math.fsum(v[k]['J'] for v in part),own_minus_J=math.fsum(v['P24']['J']-v[k]['J'] for v in part)))
    for s in STUDENTS+['mean']:
        records=[r for r in tab['bounds'] if r['domain']==d and r['batch_id']!='all' and (s=='mean' or s==r['student'])]
        tot={k:sum(r[k] for r in records) for k in ['N','n4','t','s','upper']}
        tab['bounds'].append(dict(domain=d,batch_id='all',student=s,**tot,pp=F(100*tot['upper'],tot['N'])))
    return groups

def stratify(tab,d,rows):
    for field,levels in [('band',BANDS),('quart',[1,2,3,4]),('f',[0,1,NA])]:
        for level in levels:
            for s in STUDENTS+['mean']:
                sel=[r for r in rows if r[field]==level and (s=='mean' or r['student']==s)]
                n=len(sel)
                row=dict(domain=d,student=s,field=field,level=level,events=n,questions=len({r['qid'] for r in sel}))
                for k in ['K2','K3','K4','P24',*FIX[1:],'X']:
                    row[k]=F(100*sum(r[k]['H'] for r in sel),n) if n else NA
                changes=Counter(r['P24']['H']-r['K3']['H'] for r in sel)
                row.update(fix=changes[1],harm=changes[-1],delta=row['P24']-row['K3'] if n else NA,
                    J3=math.fsum(v['K3']['J'] for v in sel)/n if n and s!='mean' else NA,
                    JP=math.fsum(v['P24']['J'] for v in sel)/n if n and s!='mean' else NA,
                    recovered=sum(v['rank'] in (3,4) for v in sel))
                tab['diagnostics'].append(row)
    for f in (1,0):
        sub=[v for v in rows if v['quart']==4 and v['f']==f]
        hits=sum(v['rank'] in (3,4) for v in sub)
        assert (hits,len(sub))=={('C',1):(92,465),('C',0):(151,2807),('V',1):(227,1067),('V',0):(310,5381)}[d,f]
        tab['anchors'].append(dict(domain=d,quart=4,f=f,recovered=hits,events=len(sub)))

def transfers(tab,events,obs):
    by=defaultdict(list)
    for p in sorted(events,key=lambda x:x['pair_id']):
        k,s=p['rule'],p['student']
        a,b=[obs[STUDENTS.index(s)][p[x]] for x in 'ab']
        used=int(p['status']=='exchange')
        g=used*int(a['rank']==4)
        l=used*int(b['rank']==3)
        benefit=used*(a['K3']['J']-a['K4']['J'])
        harm=used*(b['K2']['J']-b['K3']['J'])
        assert min(benefit,harm)>=0
        row=dict(**p,g=g,l=l,net=g-l,benefit=benefit,harm=harm,J_change=harm-benefit,
            unchanged_benefit=benefit*(1-g),unchanged_harm=harm*(1-l))
        tab['transfers'].append(row)
        if used:
            assert g==a[k]['H']-a['K3']['H'] and l==b['K3']['H']-b[k]['H']
            by[p['domain'],s,k].append(row)
    for st in tab['students']:
        d,s,k=st['domain'],st['student'],st['rule']
        if k not in SW:
            continue
        sub=by[d,s,k]
        assert st['fix']==sum(x['g'] for x in sub) and st['harm']==sum(x['l'] for x in sub)
        assert abs(st['J_change']-math.fsum(x['J_change'] for x in sub)/st['N'])<1e-10
        row=dict(domain=d,student=s,rule=k,exchanges=len(sub))
        for col in ['benefit','harm']:
            total=math.fsum(x[col] for x in sub)
            same=math.fsum(x['unchanged_'+col] for x in sub)
            row[col]=total
            row['unchanged_'+col]=same
            row['share_'+col]=same/total if total else NA
            row['count_'+col]=sum(x['unchanged_'+col]>0 for x in sub)
        for col in ['harm','J_change']:
            tail=sorted([x[col] for x in sub if x[col]>0],reverse=True)
            row['max_'+col]=max(tail,default=0)
            row['top5_'+col]=math.fsum(tail[:5])
        tab['continuous'].append(row)
        if k=='P24':
            for sign,side in [(1,'increase'),(-1,'decrease')]:
                selected=sorted([x for x in sub if sign*x['J_change']>0],key=lambda r:(-sign*r['J_change'],r['pair_id']))
                for x in selected[:5]:
                    tab['examples'].append(dict(direction=side,**x))

def bootstrap(groups,draws=10000):
    keys=['P24',*FIX,'X']
    mat=[]
    js=[]
    for _,rows in sorted(groups.items()):
        h=counts(rows)
        mat.append([len(rows)//4]+[int(3*h[k]) for k in keys])
        js.append([math.fsum(v[k]['J'] for v in rows if v['student']==s) for s in STUDENTS for k in ['K3','P24']])
    size=len(mat)
    mat=np.array(mat,dtype=np.int64)
    rng=np.random.Generator(np.random.PCG64(24024))
    result=[]
    for i in range(draws):
        ix=rng.integers(0,size,size=size,dtype=np.int64)
        n,p,*controls,x=map(int,mat[ix].sum(axis=0))
        scale=F(25,3*n)
        row=dict(draw=i+1,N=n,delta=(p-controls[0])*scale,gamma=(p-max(controls))*scale,I=(p-x)*scale)
        for j in range(4):
            a,b=[math.fsum(js[u][v] for u in ix) for v in [2*j,2*j+1]]
            row['J'+str(j)]=ratio(b,a)
        result.append(row)
    return result

def decide(tab):
    c,v=tab['summary']
    ci={}
    for k in ['delta','gamma','I','J0','J1','J2','J3']:
        seq=sorted(r[k] for r in tab['bootstrap'])
        ci[k+'_low'],ci[k+'_high']=seq[249],seq[9749]
    cs,vs=[[r for r in tab['students'] if r['domain']==d and r['rule']=='P24'] for d in 'CV']
    check=dict(space=next(r['pp'] for r in tab['bounds'] if r['domain']=='C' and r['student']=='mean'),
        delta=c['delta'],lo=ci['delta_low'],positive=sum(z['delta']>0 for z in cs),vd=v['delta'],
        nonworse=sum(z['nonworse'] for z in cs),safe=int(all(z['safe'] for z in cs)),vsafe=int(all(z['safe'] for z in vs)),
        gamma=c['gamma'],gl=ci['gamma_low'],vg=v['gamma'],own=c['I'],il=ci['I_low'],vi=v['I'])
    return dict(stage=gate(**check),**check,**ci)

def run():
    guard('C')
    items=load('view.bin')
    plans,flags=zip(*(load(f'B{j}.bin') for j in range(4)))
    obs=[load(f'eval{j}.bin') for j in range(4)]
    domains=prepare(items,obs,plans,flags)
    tab=defaultdict(list)
    for d in 'CV':
        rows=domains[d]
        tab['repeat'].extend(repeat(rows,plans))
        groups=summarize(tab,d,rows)
        stratify(tab,d,rows)
        if d=='C':
            tab['bootstrap']=bootstrap(groups)
    transfers(tab,load('transfers.bin'),obs)
    tab['decision']=[decide(tab)]
    assert len(tab['repeat'])==43588
    for name,data in tab.items():
        csvout(R/(name+'.csv'),data)
    finalize('C')
    print(tab['decision'])

def finalize(parent):
    assert all(sha(R/k)==v for k,v in read(P/'plans.json')['public'].items())
    manifest={p.name:dict(rows=sum(1 for _ in p.open('rb'))-1,bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(R.glob('*.csv'))}
    save(R/'manifest.json',manifest)
    save(P/'result.json',dict(manifest=sha(R/'manifest.json')))
    lock('results',['result.json'],parent)
