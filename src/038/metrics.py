"""038. Exact question-level statistics, including paired IF before fold pooling."""
from fractions import Fraction as F
from collections import Counter,defaultdict
from itertools import product
import math
from baseline import classify

ARMS='BMPJL'
PRIMARY=('JB','JM','JP','JL')
PAIRS=(*PRIMARY,'PB','LP')
METRICS=('K','S','H','Kx','Ky','Sx','Sy','Kx_credit','Ky_credit','Sx_credit','Sy_credit','mean')
RISKS=(('JB','K'),('JB','H'),('JB','IF'),('JR','K'),('JA','IF'))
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
            low,high=float(rate)-2.498*se,float(rate)+2.498*se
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

def stop(ds,weak,wins,alarm,blocked=False):
    assert len(ds)==len(wins)==4
    if blocked:
        return 1
    if min(ds)<=0:
        return 2
    if min(ds)<2 or weak or min(wins)<3:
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
    ds=[]
    wins=[]
    weak=False
    for ab in PRIMARY:
        r=lookup[ab,'S','all']
        d=F(100*r['total'],r['n'])
        w=sum(lookup[ab,'S',f]['total']>0 for f in range(4))
        low=lower_le(r,F('2.498'),0,False)
        if alt:
            assert low==(d<=0 or r['total']**2*(r['n']-1)<=F('2.498')**2*(r['n']*r['squares']-r['total']**2))
        weak|=low
        ds.append(d)
        wins.append(w)
        alerts.update({ab+'_d':float(d),ab+'_wins':w,ab+'_lower':int(low),ab+'_nonpos':int(d<=0),ab+'_few':int(w<3)})
    bad=min(ds)<2 or weak or min(wins)<3
    t=next(i for i,v in enumerate([False,any(d<=0 for d in ds),bad,alarm,True],1) if v) if alt else stop(ds,weak,wins,alarm)
    return dict(trigger=t,D=float(min(ds)),blocked=0,nonpos=int(min(ds)<=0),small=int(min(ds)<2),unstable=int(bad),
                alarm=int(alarm),risk=int(risk),passed=int(t==5),**alerts)

def subset(qs,f):
    return [q for q in qs if f=='all' or q['fold']==f]

def frequency(rows,f,keys):
    hits=Counter(tuple(q[h][m] for h,m in keys) for q in rows)
    return [dict(fold=f,**{h+'_'+m:v for (h,m),v in zip(keys,b)},n=hits[b]) for b in product(range(2),repeat=len(keys))]

def main_tables(pool,guards,path):
    alt=path=='direct'
    out=defaultdict(list)
    for q in pool:
        for arm in ARMS+'R':
            q[arm]=features(q['data'][arm][path],alt)
    for f in FOLDS:
        rows=subset(pool,f)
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
            out['s32']+=frequency(rows,f,[(a,'S') for a in ARMS])
            out['rk']+=frequency(rows,f,[('R','K'),('J','K')])
            for ab in PAIRS:
                for row in frequency(rows,f,list(product(ab,'KS'))):
                    a,b=ab
                    out['joint'].append(dict(pair=ab,fold=f,left_K=row[a+'_K'],left_S=row[a+'_S'],
                        right_K=row[b+'_K'],right_S=row[b+'_S'],n=row['n']))
        for ab in (*PAIRS,'JR','JA'):
            a,b=ab
            choices=('K',) if ab=='JR' else ('IF',) if ab=='JA' else (*METRICS,'IF')
            for m in choices:
                if m=='IF':
                    x,y=guards[a,f],guards[b,'all' if b=='A' else f]
                else:
                    x,y=[[q[h][m] for q in rows] for h in ab]
                stat=pair(x,y,m,alt,f=='all' and m=='S' and ab in PRIMARY)
                out['paired'].append(dict(fold=f,pair=ab,metric=m,**stat))
    out['decision']=[decide(out['paired'],alt)]
    return out

def equivalent(x,y,continuous=False):
    assert x.keys()==y.keys()
    for table in x:
        for a,b in zip(x[table],y[table],strict=True):
            assert a.keys()==b.keys()
            for key,v in a.items():
                if isinstance(v,float):
                    assert math.isclose(v,b[key],rel_tol=1e-9 if table=='components' else 0,abs_tol=1e-8),(table,key)
                else:
                    assert v==b[key],(table,key)

def diagnostics(pool,path,real):
    alt=path=='direct'
    out=defaultdict(list)
    for q in pool:
        l,r=q['lengths']
        prev=[features(q['data'][h][path],alt) for h in 'BMX']
        group='any' if any(row['S'] for row in prev) else 'lostK' if not all(row['K'] for row in prev) else 'target'
        if alt:
            assert group==q['group']
        q['group']=group
        q['length']='near' if 10*abs(l-r)<=max(l,r) else 'other'
        q[path+'_detail']={arm:{m:info(*q['data'][arm][path][i:i+2],alt) for i,m in [(0,'K'),(2,'S')]} for arm in ARMS}
    if real:
        assert Counter(q['group'] for q in pool)==dict(target=198,lostK=157,any=669)
        assert [sum(q['group']=='target' for q in subset(pool,f)) for f in range(4)]==[50,54,47,47]
        assert sum(q['length']=='near' for q in pool)==421
    for field,labels in [('group',('target','lostK','any')),('length',('near','other'))]:
        for label in labels:
            rows=[q for q in pool if q[field]==label]
            for a,b in PAIRS:
                counts={arm:sum(q[arm]['S'] for q in rows) for arm in ARMS}
                p=pair([q[a]['S'] for q in rows],[q[b]['S'] for q in rows],'S',alt)
                out['diagnostics'].append(dict(layer=field,label=label,pair=a+b,**{'n'+str(i):len(subset(rows,i)) for i in range(4)},**counts,**p))
    for f in FOLDS:
        sub=subset(pool,f)
        for a,h in PRIMARY:
            ct=Counter((q[a]['K']-q[h]['K'],q[a]['S']-q[h]['S']) for q in sub)
            out['cross']+=[dict(fold=f,pair=a+h,K=i,S=j,n=ct[i,j]) for i,j in product([-1,0,1],repeat=2)]
            for mat in 'KS':
                moves=Counter(tuple(q[path+'_detail'][z][mat]['cls'] for z in [h,a]) for q in sub)
                gains=sum(moves[x,'P'] for x in 'OU')
                losses=sum(moves['P',x] for x in 'OU')
                assert gains-losses==sum(q[a][mat]-q[h][mat] for q in sub)
                dirs={}
                for j in 'xy':
                    d=[q[a][mat+j]-q[h][mat+j] for q in sub]
                    dirs[j+'_up']=d.count(1)
                    dirs[j+'_down']=d.count(-1)
                    dirs[j+'_net']=sum(d)
                out['transitions'].append(dict(fold=f,pair=a+h,material=mat,n=len(sub),
                    **{x+y:moves[x,y] for x,y in product('POU',repeat=2)},up=gains,down=losses,net=gains-losses,**dirs))
        for h in 'PJL':
            obs=defaultdict(list)
            for q in sub:
                g=q['data'][h][path]
                K,S=[q[path+'_detail'][h][m] for m in 'KS']
                def add(k,x):
                    obs[k].append(float(x))
                gap=((F(g[0])-F(g[2]))**2+(F(g[1])-F(g[3]))**2)/2
                c=(K['C']-S['C'])**2
                t=(K['t']-S['t'])**2
                assert c+t==gap
                add('alignment',gap)
                add('offset_square',c)
                add('response_square',t)
                for j,m in enumerate('KS'):
                    for feature in ['t','absC','weak']:
                        add(m+'_'+feature,[K,S][j][feature])
                    add(m+'_energy',sum(F(x)**2 for x in g[2*j:2*j+2])/2)
            den=sum(math.fsum(obs[m+'_energy']) for m in 'KS')/2
            for k,v in obs.items():
                total=math.fsum(v)
                mean=total/len(sub)
                out['components'].append(dict(arm=h,fold=f,feature=k,n=len(sub),total=total,
                    squares=math.fsum(x*x for x in v),mean=mean,rms=math.sqrt(mean) if k.endswith('energy') else 'NA',
                    ratio=total/den if k=='alignment' and den else 'NA'))
    return out
