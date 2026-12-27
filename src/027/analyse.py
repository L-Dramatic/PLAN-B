"""Question-weighted exact analysis. No random sampling."""
from fractions import Fraction as F
from base import *

def rank(rows):
    return sorted(rows,key=lambda x:(-x['score'],x['step'],x['line']))

def state(x,L):
    p=min(768,x['p'])
    r=min(p,max(0,L-x['c']-1))
    return 'F' if r==p else 'Z' if r==0 else 'P'

def choose(a,window='main'):
    clean=[x for x in a if x['clean']]
    pool=clean or a[:1]
    y=[x[window]['Y'] for x in pool]
    mu=F(sum(y),len(y))
    return clean,pool,y[0]-mu,max(y)-mu

def replace(c):
    if not c or not c[0]['main']['Y']:
        return 0,0,[],None
    fits=[i for i,x in enumerate(c,1) if x['B'] and x['p']+x['r']<=2048]
    overflow=[x['rank'] for x in c if x['main']['V'] and x['p']+x['r']>2048]
    return 1,int(bool(fits)),overflow,min(fits,default=None)

def stats(s,t,n):
    delta=100*s/n
    se=100*math.sqrt((t-s*s/n)/(n*(n-1)))
    return float(delta),se,float(delta)-1.96*se,float(delta)+1.96*se

def stage(limit,delta,low,match,boxed,residual):
    if limit<2 or delta<2:
        return 2
    if min(low,match,boxed)<=0:
        return 3
    if residual<1:
        return 4
    return 5

def features(p,x):
    m=x['main']
    d={k:x[k] for k in ('O','B','existing','mismatch','changed','cap','repeat','parsed_present','parsed','match')}
    d.update({k:m[k] for k in ('V','Y','last','partial','eos_only')})
    d.update(no_O=1-x['O'],loss_OB=x['O']*(1-x['B']),gain_OB=x['B']*(1-x['O']),
             no_V=1-m['V'],only_last=m['last']*m['V'],identical=int(p['main']['signature']==m['signature']),
             both_end=x['end'],cap_with_box=x['cap']*x['B'],short_no_O=int(x['c']<256 and not x['O']))
    for k,pos,neg in [('before',p['B'],x['B']),('after',p['main']['V'],m['V'])]:
        d[k+'_guess2']=1+pos-neg
        d[k+'_coverage']=int(pos!=neg)
        d[k+'_right']=pos*(1-neg)
    for i in range(4):
        d[f'cell{i}']=int(i==2*x['cap']+x['repeat'])
        d[f'Y{i}']=d[f'cell{i}']*m['Y']
    return d

def arm(p,rows):
    cnt=collections.Counter()
    for x in rows:
        cnt.update(features(p,x))
    return {k:F(v,len(rows)) for k,v in cnt.items()}

def question(q,rows):
    pos,a=[rank([r for r in rows if r['label']==label]) for label in [1,0]]
    for group in [pos,a]:
        assert all(r['rank']==i for i,r in enumerate(group,1))
    p=pos[0]
    assert all(x['p']==p['p'] for x in rows)
    c,pool,d,limit=choose(a)
    t=pool[0]
    box=[x for x in c if x['B']]
    db=box[0]['main']['Y']-F(sum(x['main']['Y'] for x in box),len(box)) if box else F(0)
    mismatch=any(x['mismatch'] for x in pool)
    L,R,over,j=replace(c)
    arms={k:arm(p,g) for k,g in [('TA',a[:1]),('UA',a),('TC',pool[:1]),('UC',pool),('positive',[p])]}
    assert arms['TC']['Y']-arms['UC']['Y']==d
    old=collections.Counter(state(x,2048)+state(y,2048) for x in pos for y in a)
    old_u=F(old['FZ']+old['ZF'],len(pos)*len(a))
    old_t=state(p,2048)+state(a[0],2048)
    long=state(p,4096)+state(a[0],4096) in ('FZ','ZF')
    if long:
        assert any('long_check' in x for x in [p,a[0]])
    cost={}
    if j:
        alt=c[j-1]
        for name,getter in [('score',lambda r:r['score']),('visible',lambda r:r['main']['tokens']),
                            ('R',lambda r:r['r']),('native',lambda r:r['native']),('rankA',lambda r:r['rank'])]:
            before,after=getter(t),getter(alt)
            cost.update({name+'_from':before,name+'_to':after,name+'_change':after-before})
        cost['rankC_to']=j
        cost['rankC_change']=j-1
    v=dict(q=q,A=len(a),C=len(c),boxed=len(box),d=d,d2=d*d,limit=limit,M=int(limit>0),K=int(d>0),
           db=db,dm=0 if mismatch else d,zeroed=int(mismatch),small=int(p['p']<1024),
           ds=choose(a,'small')[2] if p['p']<1024 else 0,
           L0=L,R0=R,J0=L-R,third=int(bool(j) and j<=3),overflow=len(over),overflow_q=int(bool(over)),
           empty=int(not c),single=int(len(c)==1),empty_B=int(not box),old_u=old_u,
           FZ=int(old_t=='FZ'),ZF=int(old_t=='ZF'),forced=int(old_u==1),FF=int(old['FF']>0),long=int(long))
    detail=dict(positive=(p['step'],p['line']),A_ranks=[(x['step'],x['line']) for x in a],
                C_ranks=[x['rank'] for x in c],teacherA=t['rank'],repairC=j,overflowA=over,cost=cost,
                reverse=d<0,examples={k:[x['rank'] for x in a if features(p,x)[k]]
                                     for k in ('only_last','cap_with_box','short_no_O')})
    return v,arms,detail

def summarize(records):
    total=collections.Counter()
    fees=collections.defaultdict(list)
    table=collections.defaultdict(collections.Counter)
    for v,arms,detail in records:
        total.update(v)
        for name,z in arms.items():
            table[name].update(z)
        for k,f in detail['cost'].items():
            fees[k].append(f)
    h=total
    assert len(records)==N and (h['FZ'],h['ZF'],h['forced'],h['FF'],h['long'])==(2713,172,325,9995,3)
    assert abs(float(h['old_u'])-1832.0704253609736)<1e-9
    s,t=h['d'],h['d2']
    delta,se,low,high=stats(s,t,N)
    upper=100*h['limit']/N
    dm,db,res=(100*F(h[k],N) for k in ('dm','db','J0'))
    gate=stage(upper,100*s/N,low,dm,db,res)
    row=dict(N=N,TC=table['TC']['Y'],UC=table['UC']['Y'],sum_d=s,sum_d2=t,delta=delta,se=se,low=low,high=high,
             M=h['M'],K=h['K'],sum_limit=h['limit'],upper=upper,L0=h['L0'],R0=h['R0'],J0=h['J0'],
             residual_pct=res,match=dm,boxed=db,N1024=h['small'],delta1024=100*F(h['ds'],h['small']) if h['small'] else 'NA')
    decision=dict(execution_ok=1,space=int(upper>=2),effect=int(100*s/N>=2),lower_positive=int(low>0),
                  match_positive=int(dm>0),boxed_positive=int(db>0),remaining=int(res>=1),first=gate)
    diag=[]
    def add(group,name,k,val,unit='questions'):
        diag.append(dict(group=group,arm=name,metric=k,value=number(val),unit=unit))
    for name,cnt in list(table.items()):
        assert cnt['no_V']==cnt['no_O']+cnt['loss_OB']-cnt['gain_OB']+cnt['Y']
        assert cnt['Y']==cnt['B']-cnt['V']==sum(cnt[f'Y{i}'] for i in range(4))
        for k,y in cnt.items():
            if name=='positive' and (k.startswith(('before','after')) or k=='identical'):
                continue
            if k.endswith('guess2'):
                add('format',name,k[:-1],50*y/N,'pct')
            else:
                add('markers',name,k,y)
        if name!='positive':
            for k in ['before','after']:
                den=cnt[k+'_coverage']
                add('format',name,k+'_conditional',100*cnt[k+'_right']/den if den else 'NA','pct')
    for pool in ['A','C']:
        x,y=table['T'+pool],table['U'+pool]
        for k in ('O','B','V','Y','no_O','loss_OB','gain_OB','no_V','last','only_last','Y0','Y1','Y2','Y3'):
            add('paired',pool,k,100*(x[k]-y[k])/N,'pp')
        clue=50*((x['after_guess2']-x['before_guess2'])-(y['after_guess2']-y['before_guess2']))/N
        add('paired',pool,'format_gain',clue,'pp')
        assert 2*clue==100*(x['Y']-y['Y'])/N
    for k in ('A','C','boxed','empty','single','empty_B','zeroed','third','overflow','overflow_q'):
        add('pools','all',k,h[k],'rows' if k in ('A','C','boxed','overflow') else 'questions')
    for k,vals in fees.items():
        vals.sort()
        assert len(vals)==h['R0']
        unit='logp' if k.startswith('score') else 'rank' if k.startswith('rank') else 'tokens'
        add('switch',k,'mean',math.fsum(vals)/len(vals),unit)
        for pct in [25,50,75,90]:
            add('switch',k,f'p{pct}',vals[math.ceil(len(vals)*pct/100)-1],unit)
    return {k:number(v) for k,v in row.items()},decision,diag

def number(v):
    if isinstance(v,F):
        return v.numerator if v.denominator==1 else float(v)
    return v
