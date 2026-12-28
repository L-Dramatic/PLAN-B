"""037. Exact question-level statistics, including paired IF before fold pooling."""
from fractions import Fraction as F
from collections import Counter,defaultdict
from itertools import product
import math
from baseline import classify

ARMS='BMX'
PAIRS=('MB','MX','XB')
METRICS=('K','S','H','Kx','Ky','Sx','Sy','Kx_credit','Ky_credit','Sx_credit','Sy_credit','mean')
RISKS=(('MB','K'),('MB','H'),('MB','IF'),('MR','K'),('MA','IF'))
FOLDS=(*range(4),'all')

def features(g,other=False):
    if not other:
        c=classify(g)
        code=c['codes']
        pats=c['types']
        k,s=c['K'],c['S']
    else:
        code=[2 if z>0 else int(z==0) for z in [g[0],-g[1],g[2],-g[3]]]
        pats=['tie' if 1 in pair else {(2,2):'both',(2,0):'a',(0,2):'b',(0,0):'reverse'}[pair]
              for pair in (tuple(code[:2]),tuple(code[2:]))]
        k,s=[int(z=='both') for z in pats]
    out=dict(K=k,S=s,H=k*s,mean=F(sum(code),8),KT=pats[0],ST=pats[1])
    for label,v in zip(('Kx','Ky','Sx','Sy'),code):
        out[label]=int(v==2)
        out[label+'_credit']=F(v,2)
    return out

def info(x,y,alt=False):
    x,y=F(x),F(y)
    c=(x+y)/2
    t=(x-y)/2
    w=min(x,-y)
    assert w==t-abs(c) and (w>0)==(x>0>y)
    assert math.isclose(float(w),float(t)-abs(float(c)),abs_tol=1e-12,rel_tol=1e-12)
    if alt:
        cls='P' if t>abs(c) else ('U' if t<=0 else 'O')
    else:
        cls='P' if x>0>y else 'O' if x>y else 'U'
    return dict(t=t,C=c,absC=abs(c),weak=w,side='tie' if x==-y else ('x' if x< -y else 'y'),cls=cls)

def moments(x,y,alt=False,star=False):
    z=[a-b for a,b in zip(x,y,strict=True)]
    n=len(z)
    s=sum(z)
    q=sum(a*a for a in z)
    mean=F(s,n) if n else None
    rate=100*mean if n else 'NA'
    se=lo=hi=low=high=zero='NA'
    if n>1:
        if alt:
            var=sum((t-mean)**2 for t in reversed(z))/(n*(n-1))
        else:
            var=(F(q)-F(s*s,n))/(n*(n-1))
        se=100*math.sqrt(var)
        lo,hi=float(rate)-1.96*se,float(rate)+1.96*se
        zero=int(var==0)
        if star:
            low,high=float(rate)-2.2414*se,float(rate)+2.2414*se
    p=sum(a>0 for a in z)
    m=sum(a<0 for a in z)
    assert s==sum(x)-sum(y)
    return dict(n=n,left=sum(x),right=sum(y),up=p,down=m,same=n-p-m,total=s,squares=q,
                pp=float(rate) if n else 'NA',se=se,lo=lo,hi=hi,lo_star=low,hi_star=high,constant=zero)

def pair(x,y,metric,alt=False,star=False):
    r=moments(x,y,alt,star)
    b=d='NA'
    if metric in ('K','S','H','Kx','Ky','Sx','Sy'):
        b=sum(a*t for a,t in zip(x,y))
        d=len(x)-r['up']-r['down']-b
        assert b>=0 and d>=0 and r['total']==r['up']-r['down'] and r['same']==b+d
    return dict(**r,both=b,neither=d)

def lower_le(row,crit,limit,strict):
    n=row['n']
    delta=F(100*row['total'],n)-limit
    rad=10000*crit**2*(F(row['squares'])-F(row['total']**2,n))/(n*(n-1))
    return delta<0 or (delta**2<rad if strict else delta**2<=rad)

def stop(dB,dX,weak,wb,wx,alarm,blocked=False):
    if blocked:
        return 1
    if dB<=0 or dX<=0:
        return 2
    if min(dB,dX)<2 or weak or min(wb,wx)<3:
        return 3
    return 4 if alarm else 5

def decide(pairs,alt):
    lookup={(r['pair'],r['metric'],r['fold']):r for r in pairs}
    alerts={}
    for name,metric in RISKS:
        r=lookup[name,metric,'all']
        key=name+'_'+metric
        alerts[key+'_alarm']=int(100*r['total']< -2*r['n'])
        alerts[key+'_risk']=int(lower_le(r,F('1.96'),-2,True))
    alarm=any(v for k,v in alerts.items() if k.endswith('alarm'))
    risk=any(v for k,v in alerts.items() if k.endswith('risk'))
    main=[lookup[k,'S','all'] for k in ('MB','MX')]
    d,e=[F(100*r['total'],r['n']) for r in main]
    wb,wx=[sum(lookup[k,'S',f]['total']>0 for f in range(4)) for k in ('MB','MX')]
    lb,lx=[int(lower_le(r,F('2.2414'),0,False)) for r in main]
    if alt:
        trigger=next(i for i,v in [(2,min(d,e)<=0),(3,d<2 or e<2 or lb or lx or wb<3 or wx<3),(4,alarm),(5,True)] if v)
    else:
        trigger=stop(d,e,lb or lx,wb,wx,alarm)
    return dict(trigger=trigger,dB=float(d),dX=float(e),D=float(min(d,e)),wins_B=wb,wins_X=wx,
                nonpos_B=int(d<=0),nonpos_X=int(e<=0),small=int(min(d,e)<2),
                lower_B=lb,lower_X=lx,few_B=int(wb<3),few_X=int(wx<3),alarm=int(alarm),risk=int(risk),**alerts)

def subset(qs,f):
    return [q for q in qs if f=='all' or q['fold']==f or (f=='other' and q['fold']!=2)]

def frequency(rows,f,keys):
    hits=Counter(tuple(q[h][m] for h,m in keys) for q in rows)
    return [dict(fold=f,**{h+'_'+m:v for (h,m),v in zip(keys,b)},n=hits[b]) for b in product(range(2),repeat=len(keys))]

def main_tables(pool,guards,path):
    alt=path=='direct'
    out=defaultdict(list)
    for q in pool:
        for arm in 'BMXR':
            q[arm]=features(q['data'][arm][path],alt)
    for f in (*FOLDS,'other'):
        rows=subset(pool,f)
        if f!='other':
            for arm in ARMS:
                vals=[q[arm] for q in rows]
                rec=dict(arm=arm,fold=f,n=len(rows))
                for m in METRICS:
                    rec[m]=sum(v[m] for v in vals)
                    rec[m+'_rate']=F(rec[m],len(rows))
                for k,t in product('KS',('both','a','b','reverse','tie')):
                    rec[k+'_'+t]=sum(v[k+'T']==t for v in vals)
                rec['IF']=sum(guards[arm,f],F(0))/len(guards[arm,f])
                out['summary' if f=='all' else 'repeat'].append(rec)
            if f!='all':
                for file,keys in [('s8',[(a,'S') for a in ARMS]),('joint',list(product(ARMS,'KS'))),('rk',[('R','K'),('M','K')])]:
                    out[file]+=frequency(rows,f,keys)
        for ab in (*PAIRS,'MR','MA'):
            a,b=ab
            choices=('K',) if ab=='MR' else ('IF',) if ab=='MA' else (*METRICS,'IF')
            for m in choices:
                if f=='other' and m!='K':
                    continue
                if m=='IF':
                    x,y=guards[a,f],guards[b,'all' if b=='A' else f]
                else:
                    x,y=[[q[h][m] for q in rows] for h in ab]
                stat=pair(x,y,m,alt,f=='all' and m=='S' and ab in ('MB','MX'))
                out['paired'].append(dict(fold=f,pair=ab,metric=m,**stat))
            if ab in PAIRS:
                ct=Counter((q[a]['K']-q[b]['K'],q[a]['S']-q[b]['S']) for q in rows)
                out['cross']+=[dict(fold=f,pair=ab,K=i,S=j,n=ct[i,j]) for i,j in product([-1,0,1],repeat=2)]
    out['decision']=[decide(out['paired'],alt)]
    return out

def equivalent(x,y,continuous=False):
    assert x.keys()==y.keys()
    for table in x:
        for a,b in zip(x[table],y[table],strict=True):
            assert a.keys()==b.keys()
            for key,v in a.items():
                if isinstance(v,float) or continuous and table=='components' and isinstance(v,F):
                    assert abs(v-b[key])<=1e-8,(table,key)
                else:
                    assert v==b[key],(table,key)

def annotate(pool,path):
    alt=path=='direct'
    for q in pool:
        l,r=q['L']
        q['length']='near' if 10*abs(l-r)<=max(l,r) else 'other'
        a,b=[q['data']['shared'+k] for k in 'KS']
        if alt:
            x,y=a[path],b[path]
            t=x[0]>0>x[1] and y[0]>0>y[1] and (min(x[2:]+y[2:])>0 or max(x[2:]+y[2:])<0)
        else:
            t=a['K']==b['K']==1 and a['types'][1]==b['types'][1] and a['types'][1] in ('a','b')
        if alt:
            assert q['T']==t
        q['T']=t
        q['target']='T' if t else 'rest'
        q[path+'_detail']={arm:{m:info(*q['data'][arm][path][i:i+2],alt) for i,m in [(0,'K'),(2,'S')]} for arm in ARMS}

def diagnostics(pool,path,real):
    out=defaultdict(list)
    alt=path=='direct'
    annotate(pool,path)
    if real:
        target=[q for q in pool if q['T']]
        assert len(target)==151 and sum(q['data']['sharedS']['types'][1]=='a' for q in target)==91
        assert [len(subset(target,i)) for i in range(4)]==[45,42,30,34]
        assert sum(q['length']=='near' for q in pool)==421
    for dim,labels in [('target',('T','rest')),('length',('near','other'))]:
        for label in labels:
            sub=[q for q in pool if q[dim]==label]
            for h in 'BX':
                counts={arm:sum(q[arm]['S'] for q in sub) for arm in ARMS}
                p=pair([q['M']['S'] for q in sub],[q[h]['S'] for q in sub],'S',alt)
                out['diagnostics'].append(dict(layer=dim,label=label,pair='M'+h,**counts,**p))
    for f in FOLDS:
        sub=subset(pool,f)
        for ref in 'BX':
            for mat in 'KS':
                key=dict(fold=f,pair='M'+ref,material=mat,n=len(sub))
                moves=Counter()
                sides=Counter()
                for q in sub:
                    a,b=[q[path+'_detail'][arm][mat] for arm in [ref,'M']]
                    moves[a['cls'],b['cls']]+=1
                    w=a['side']
                    if w=='tie':
                        sides['tied']+=1
                        continue
                    v='y' if w=='x' else 'x'
                    up=q['M'][mat+w]>q[ref][mat+w]
                    down=q['M'][mat+v]<q[ref][mat+v]
                    sides['weak_up']+=up
                    sides['strong_down']+=down
                    sides['together']+=up and down
                gains=sum(moves[x,'P'] for x in 'OU')
                losses=sum(moves['P',x] for x in 'OU')
                assert gains-losses==sum(q['M'][mat]-q[ref][mat] for q in sub)
                dirs={}
                for j in 'xy':
                    d=[q['M'][mat+j]-q[ref][mat+j] for q in sub]
                    dirs[j+'_up']=d.count(1)
                    dirs[j+'_down']=d.count(-1)
                out['transitions'].append(dict(**key,**{x+y:moves[x,y] for x,y in product('POU',repeat=2)},
                    up=gains,down=losses,net=gains-losses,**{k:sides[k] for k in ('tied','weak_up','strong_down','together')},**dirs))
            for feature in ('t','absC','weak'):
                a,b=[[q[path+'_detail'][arm]['S'][feature] for q in sub] for arm in ['M',ref]]
                z=[x-y for x,y in zip(a,b)]
                out['components'].append(dict(fold=f,pair='M'+ref,feature=feature,n=len(a),
                    left_mean=sum(a)/len(a),right_mean=sum(b)/len(a),mean=sum(z)/len(a),total=sum(z),squares=sum(d*d for d in z)))
    return out
