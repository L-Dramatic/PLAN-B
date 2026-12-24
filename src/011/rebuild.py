"""Read-only independent reconstruction. Python standard library only."""
import csv,io,re
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
from statistics import median
from planes import points,solve

NA = 'NA'
rates = [1,2,F(5,2),3,4]
cells = ['H4','A4','H1','A1']
weights = [(v,tuple(int(x*12) for x in v)) for v in sorted(points(1))]
assert len(weights)==8 and all(list(v)==[F(x,12) for x in w] for v,w in weights)


def div(a,b):
    return F(a,b) if b else NA


def passed(r):
    return r!=NA and r>=F(1,20)


def rank(a):
    v = sorted(a)
    return [v[(len(v)*p+99)//100-1] for p in (50,90,95,99)]


def tau(x,m):
    return [x[m+i] for i in '1234']


def service(a,b):
    diff = [x-y for x,y in zip(a,b)]
    d = [sum((i+1)*diff[i] for i in range(j)) for j in range(1,5)]
    z = sum(x*y for x,y in zip(diff,(30,40,45,48)))
    low = min(sum(x*y for x,y in zip(diff,w)) for _,w in weights)
    assert d[-1]==0 and (low<0)==(min(d)<0)
    return dict(D1=d[0],D2=d[1],D3=d[2],delta30=z,risk=int(low<0),min_delta12=low)


def load(folder,c):
    rows = []
    qs = None
    for b in range(4):
        with (folder/'repeat'/f'{c}-b{b}.csv').open(encoding='utf8',newline='') as f:
            part = list(csv.DictReader(f))
        if qs is None:
            qs = sorted(set(x['qid'] for x in part))
        assert len(qs)==30 and all(re.fullmatch('[0-9a-f]{16}',q) for q in qs)
        keys = [(c,q,seed,s) for q in qs for seed in range(25*b,25*b+25) for s in 'AB']
        for raw,key in zip(part,keys,strict=True):
            x = {k:v if k in ('cell','qid','side') else int(v) for k,v in raw.items()}
            assert tuple(x[k] for k in ('cell','qid','seed','side'))==key
            n,w = x['n'],x['W']
            assert 4<=n<=32 and w==x['S0_T'] and x['verified']==1 and x['old'] in (0,1)
            for m in 'PG':
                assert all(x[m+'_'+k]==n for k in 'issued finished consumed n certified'.split())
                assert x[m+'_same_winner']==x[m+'_same_stop']==1 and not x[m+'_cancelled']
                assert 1<=x[m+'_peak']<=4 and 1<=x[m+'_bursts']<=n
                t = tau(x,m)
                assert min(t)>=0 and sum(t)==x[m+'_T'] and sum(i*y for i,y in enumerate(t,1))==w==x[m+'_W']
                x[m+'30'] = sum(i*y for i,y in zip((30,40,45,48),t))
            assert x['gain']==x['P_T']-x['G_T']>=0 and 0<=x['early']<=n and x['advance']>=x['early']
            assert not x['late'] and (x['early'] or x['gain']==0)
            assert all(x[k]==v for k,v in service(tau(x,'P'),tau(x,'G')).items())
            assert x['reverse']==int(x['gain']>0 and x['delta30']<0)
            rows.append(x)
    return sorted(rows,key=lambda x:(x['qid'],x['seed'],x['side']))


def total(rows,k):
    return sum(x[k] for x in rows)


def stats(rows):
    result = dict(rows=len(rows))
    for k in 'P_T G_T W gain n early advance P_bursts G_bursts risk delta30 reverse'.split():
        result[k] = total(rows,k)
    v = [x['gain'] for x in rows]
    result.update(R=div(result['gain'],result['P_T']),positive=sum(t>0 for t in v),
                  equal=v.count(0),slower=sum(t<0 for t in v))
    return result


def cell_tables(c,rows,out):
    def add(table,**data):
        out[table].append(dict(cell=c,**data))
    groups = defaultdict(list)
    qs = defaultdict(list)
    for x in rows:
        qs[x['qid']].append(x)
        groups['side',x['side']].append(x)
        groups['block',x['seed']//25].append(x)
    for lo,hi,label in [(4,4,'4'),(5,8,'5-8'),(9,16,'9-16'),(17,31,'17-31'),(32,32,'32')]:
        groups['n',label] = [x for x in rows if lo<=x['n']<=hi]
    groups['filter','short'] = [x for x in rows if x['n']<32]
    groups['filter','new'] = [x for x in rows if not x['old']]
    a = stats(rows)
    for (group,val),rs in sorted(groups.items()):
        add('strata',group=group,value=val,**stats(rs),share=div(total(rs,'gain'),a['gain']))
    assert len(qs)==30 and len(rows)==6000
    byq = {q:stats(rs) for q,rs in qs.items()}
    order = sorted(qs,key=lambda q:(-byq[q]['gain'],q))
    loo = []
    for i,q in enumerate(order,1):
        part = byq[q]
        assert part['rows']==200 and len({x['old'] for x in qs[q]})==1
        add('question_pairs',qid=q,old=qs[q][0]['old'],rank=i,**part,share=div(part['gain'],a['gain']))
        p,g = (a[m]-part[m] for m in ('P_T','G_T'))
        loo.append(div(p-g,p))
        add('leave_one_out',excluded=q,P_T=p,G_T=g,gain=p-g,R=loo[-1])
    for k in ('P_T','G_T'):
        assert sum(F(t[k],200) for t in byq.values())/30==F(a[k],6000)
    qrs = [v['R'] for v in byq.values()]
    rest = stats([x for x in rows if x['qid'] not in order[:3]])
    quant = {k+str(j):val for k in ('P_T','G_T','P30','G30','delta30')
             for j,val in zip(('_p50','_p90','_p95','_p99'),rank(x[k] for x in rows))}
    special = {k:total(rows,k) for k in 'No No_won ERR ERR_won empty empty_won zero zero_votes_for_winner zero_winner'.split()}
    add('summary',**a,P_mean=F(a['P_T'],6000),G_mean=F(a['G_T'],6000),
        question_mean=sum(qrs)/30 if NA not in qrs else NA,question_median=median(qrs) if NA not in qrs else NA,
        **quant,**special,**{m+'_'+k:total(rows,m+'_'+k) for m in 'PG' for k in ['issued','finished','consumed']})
    occ = {m+i:total(rows,m+i) for m in 'PG' for i in '1234'}
    p,g = tau(occ,'P'),tau(occ,'G')
    diag = service(p,g)
    assert diag['delta30']==a['delta30']
    add('occupancy',**occ,**diag)
    minima = {}
    for r in rates:
        value,f = solve(p,g,r)
        minima[r] = value
        add('envelope',r=r,vertices=len(points(r)),R_min=value,f=' '.join(map(str,f)) if f!=NA else NA,
            P=sum(x*y for x,y in zip(p,f)) if f!=NA else NA,G=sum(x*y for x,y in zip(g,f)) if f!=NA else NA)
    assert minima[4]==a['R']
    z = [x['delta30'] for x in rows]
    parts = {}
    for flag,lbl in [(True,'fast'),(False,'equal')]:
        base = [x for x in rows if (x['gain']>0)==flag]
        parts[lbl+'_risk'] = [x for x in base if x['risk']]
        for j,mode in [(1,'fast'),(0,'equal'),(-1,'slow')]:
            parts[lbl+'_'+mode] = [x for x in base if (x['delta30']>0)-(x['delta30']<0)==j]
    counts = {k:len(v) for k,v in parts.items()}
    add('uniform_test',P30=total(rows,'P30'),G30=total(rows,'G30'),R=div(sum(z),total(rows,'P30')),
        worst30=min(z),best30=max(z),**counts,**quant)
    assert counts['fast_slow']==a['reverse']
    parts.update(advance_flat=[x for x in rows if x['early'] and not x['gain']],
                 loss=[x for x in rows if x['delta30']<0],risk=[x for x in rows if x['risk']],
                 early=[x for x in rows if x['early']],gain=[x for x in rows if x['gain']],
                 late=[x for x in rows if x['late']],slower=[x for x in rows if x['gain']<0])
    for k in ('empty','No','ERR','zero'):
        parts[k] = [x for x in rows if x[k]]
    for case,rs in parts.items():
        for rule,metric in [('first',None),('worst_example','delta30'),('worst_family','min_delta12')]:
            record = (min(rs,key=lambda x:x[metric]) if metric else rs[0]) if rs else {}
            cols = 'qid seed side n W P_T G_T gain early advance D1 D2 D3 delta30 min_delta12'.split()
            add('examples',case=case,selection=rule,count=len(rs),**{k:record.get(k,NA) for k in cols})
    pos = sum(t['gain']>0 for t in byq.values())
    low = min(loo) if NA not in loo else NA
    A,B = [stats(groups['side',s])['R'] for s in 'AB']
    checks = dict(magnitude=a['P_T']>0 and 20*a['gain']>=a['P_T'],sideA=A!=NA and A>0,sideB=B!=NA and B>0,
                  coverage=pos>=6,deletion=low!=NA and low>=F(1,25))
    overlap = total(rows,'old')//200
    add('decision',role='primary' if c=='H4' else 'direction',R=a['R'],A=A,B=B,improved=pos,loo_min=low,
        top3_share=div(a['gain']-rest['gain'],a['gain']),rest_R=rest['R'],no32_R=stats(groups['filter','short'])['R'],
        share32=div(total(groups['n','32'],'gain'),a['gain']),overlap=overlap,new_R=stats(groups['filter','new'])['R'],
        R_min_2_5=minima[F(5,2)],**checks,primary_pass=(not overlap and all(checks.values())) if c=='H4' else NA)


def build(folder):
    assert __debug__
    out = defaultdict(list)
    active = [c for c in cells if (folder/'repeat'/f'{c}-b0.csv').exists()]
    assert 'H4' in active and {x.name for x in (folder/'repeat').glob('*.csv')}=={
        f'{c}-b{i}.csv' for c in active for i in range(4)}
    for c in active:
        cell_tables(c,load(folder,c),out)
    d = {x['cell']:x for x in out['decision']}
    h = d['H4']
    h['system'] = (h['primary_pass'] and len(d)==4 and all(d[k]['magnitude'] for k in ['A4','H1'])
                   and passed(h['R_min_2_5']))
    for x in out['decision'][1:]:
        x['system'] = NA
    return out


def encode(rs):
    f = io.StringIO(newline='')
    writer = csv.DictWriter(f,list(rs[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rs)
    return f.getvalue().encode()


if __name__=='__main__':
    root = Path('reports/011')
    tables = build(root)
    for name,rs in tables.items():
        assert encode(rs)==(root/(name+'.csv')).read_bytes(),name
    print('Public match',len(tables),'primary',tables['decision'][0]['primary_pass'],'system',tables['decision'][0]['system'])
