"""Exact main analysis. The two paths invert the same blind order differently."""
from core import *
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import product
import math
CONDS=('A','A0','K','K0')
V=(-1,0,1)
TYPES=('win','reverse','plus','minus','tie')
def kind(a,b):
    return 'tie' if not a*b else 'win' if a>b else 'reverse' if b>a else 'plus' if a>0 else 'minus'

def derive(a,b,z):
    w=int(a>0>b)-int(b>0>a)
    assert not w or z==w
    return dict(x=a,y=b,z=z,w=w,type=kind(a,b))

def fractions(v):
    a,b,c,d=[F(*p) for p in v]
    x,y=a-b,c-d
    return derive(sign(x),sign(y),sign(x-y))

def integers(v):
    denom=math.prod(q for p,q in v)
    a,b,c,d=[p*(denom//q) for p,q in v]
    x=(a>b)-(a<b)
    y=(c>d)-(c<d)
    z=sign((a+d)-(b+c))
    t={(1,-1):'win',(-1,1):'reverse',(1,1):'plus',(-1,-1):'minus'}.get((x,y),'tie')
    w={'win':1,'reverse':-1}.get(t,0)
    return dict(x=x,y=y,z=z,w=w,type=t)

def interval(seq,alt=False):
    n=len(seq)
    if alt:
        hist=Counter(seq)
        s=sum(k*v for k,v in hist.items())
        q=sum(k*k*v for k,v in hist.items())
    else:
        s=sum(seq)
        q=sum(v*v for v in seq)
    r=dict(n=n,total=s,squares=q,D=100*s/n if n else 'NA',SE='NA',lo='NA',hi='NA',constant='NA')
    if n>1:
        var=(sum(v*(F(k)-F(s,n))**2 for k,v in hist.items()) if alt else q-F(s*s,n))/(n*(n-1))
        se=100*math.sqrt(var)
        r.update(SE=se,lo=r['D']-1.96*se,hi=r['D']+1.96*se,constant=int(var==0))
    return r

def decision(r,nets,blocked=False):
    s,q,n=r['total'],r['squares'],r['n']
    clean=s*s*(n-1)>F('1.96')**2*(n*q-s*s)
    a=sum(v>0 for v in nets)
    b=sum(v<0 for v in nets)
    pos=100*s>=10*n and s>0 and clean and a>=3
    neg=100*s<=-10*n and s<0 and clean and b>=3
    flags=[blocked,pos,neg,not(pos or neg)]
    return dict(first=flags.index(True)+1,item1=int(blocked),item2=int(pos),item3=int(neg),item4=int(flags[3]),
        positive_folds=a,negative_folds=b,lower_positive=int(s>0 and clean),upper_negative=int(s<0 and clean),
        T=r['D'],lo=r['lo'],hi=r['hi'])

def counts(rows):
    zs=Counter(i['z'] for i in rows)
    states=Counter(i['type'] for i in rows)
    n=len(rows)
    return dict(n=n,positive=zs[1],equal=zs[0],negative=zs[-1],net=zs[1]-zs[-1],
        **{k:states[k] for k in TYPES},x_correct=sum(i['x']>0 for i in rows),y_correct=sum(i['y']<0 for i in rows),
        pos_not_win=zs[1]-states['win'],neg_not_reverse=zs[-1]-states['reverse'],
        win_pct=100*states['win']/n,reverse_pct=100*states['reverse']/n)

def tables(items,alt):
    out=defaultdict(list)
    nets=[]
    for f in [0,1,2,3,'all']:
        qs=[r for r in items if f=='all' or r['fold']==f]
        assert len(qs)==(1024 if f=='all' else 256)
        for h in CONDS:
            values=[r[h] for r in qs]
            c=counts(values)
            for k in ['empty_s','empty_v','zero4','zero_g','equal_nonzero']:
                c[k]=sum(v[k] for v in values)
            assert c['zero_g']+c['equal_nonzero']==c['equal']
            out['summary' if f=='all' else 'repeat'].append(dict(fold=f,condition=h,**c))
            if f!='all':
                freq=Counter((v['x'],v['y'],v['z']) for v in values)
                out['states']+=[dict(fold=f,condition=h,x=a,y=b,z=z,n=freq[a,b,z]) for a,b,z in product(V,repeat=3)]
            for k in ['z','w','z-w']:
                stat=interval([v[k] if k!='z-w' else v['z']-v['w'] for v in values],alt)
                out['moments'].append(dict(fold=f,condition=h,metric=k,**stat))
                if h=='A' and k=='z':
                    if f=='all':
                        out['decision']=[decision(stat,nets)]
                    else:
                        nets.append(stat['total'])
        for a,b in [('A','A0'),('K','K0'),('A','K')]:
            name=a+'-'+b
            pairs=[(q[a]['z'],q[b]['z']) for q in qs]
            if f!='all':
                freq=Counter(pairs)
                out['paired']+=[dict(fold=f,pair=name,left=x,right=y,n=freq[x,y]) for x,y in product(V,repeat=2)]
            if b!='K':
                out['moments'].append(dict(fold=f,condition=name,metric='delta_z',**interval([x-y for x,y in pairs],alt)))
    return out

def run():
    verify('predict')
    verify('build')
    route=read(P/'route.json')
    order,inv=route['order'],route['inverse']
    check_route(order,inv,16384)
    with (P/'scores.jsonl').open() as src:
        raw=[json.loads(line) for line in src]
    assert len(raw)==16384
    back=[raw[i][0] for i in inv]
    other=[None]*len(back)
    for j,i in enumerate(order):
        other[i]=raw[j][1]
    assert back==other
    results=[]
    for vec,fn in [(back,fractions),(other,integers)]:
        items=[]
        for i,q in enumerate(route['questions']):
            r=dict(key=q['key'],fold=q['fold'],near=q['near'])
            for j,h in enumerate(CONDS):
                start=4096*j+4*i
                v=vec[start:start+4]
                val=fn(v)
                val.update(empty_s=0 in q[h]['u'],empty_v=0 in q[h]['v'],zero4=not any(x for x,y in v),
                    zero_g=val['x']==val['y']==0,equal_nonzero=val['z']==0 and val['x']!=0,scores=v)
                r[h]=val
            items.append(r)
        results.append(items)
    assert results[0]==results[1]
    main=tables(results[0],False)
    assert main==tables(results[1],True)
    write(P/'lexical.json',results)
    examples=defaultdict(list)
    for r in sorted(results[0],key=lambda r:r['key'].encode()):
        k=str((r['A']['z'],r['A']['type']))
        if len(examples[k])<5:
            examples[k].append(r['key'])
    write(P/'examples.json',examples)
    for name,rows in main.items():
        csvout(P/(name+'.csv'),rows)
    seal('main',['lexical.json','examples.json','predict.lock','build.lock']+[k+'.csv' for k in main])
