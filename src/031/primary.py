"""031. Anonymous positions only, exact scores and question-level accounting."""
from collections import Counter
from fractions import Fraction as F
from itertools import groupby
from math import isfinite, sqrt

ARMS='AGCDB'
PAIRS=('CD','CB','DA','BA','CA')
DIR='SLT'

def restore(layout,records):
    cursor=0
    pool=[]
    for m in layout:
        lengths=m['original_lengths']
        k=len(lengths)
        order=m['order']
        assert 2<=k<=8 and m['start']==cursor
        assert len(m['ids'])==len(set(m['ids']))==len(m['inverse'])==k
        assert sorted(order)==list(range(k))
        pos=[None]*k
        for j,i in enumerate(order):
            assert m['inverse'][i]==j and type(lengths[i]) is int and lengths[i]>=0
            a,g=[float.fromhex(z['logit']) for z in records[cursor:cursor+2]]
            assert isfinite(a) and isfinite(g)
            pos[i]=(lengths[i],F.from_float(a),F.from_float(g))
            cursor+=4
        pool.append(pos)
    assert cursor==len(records)
    return pool

def avg(v):
    return sum(v,F())/len(v)

def centered(la):
    l,a=map(avg,zip(*la))
    return avg([(x-l)*(y-a) for x,y in la]),avg([(x-l)**2 for x,y in la])

def penalties(row):
    ordered=sorted(g for l,a,g in row)
    t=[None]*len(row)
    j=0
    by_length=lambda i:row[i][0]
    indices=sorted(range(len(row)),key=by_length)
    for _,positions in groupby(indices,by_length):
        ids=list(positions)
        mean=avg(ordered[j:j+len(ids)])
        for i in ids:
            t[i]=mean
        j+=len(ids)
    assert sum(t)==sum(ordered) and [t[i] for i in indices]==sorted(t)
    if len(set(map(by_length,indices)))==len(row):
        assert sorted(t)==ordered
    return t

def predict(pool):
    stats=[centered([(l,a) for l,a,_ in row]) for row in pool]
    sp,sq=map(sum,zip(*stats))
    out=[]
    for row,(p,q) in zip(pool,stats,strict=True):
        slope=(sp-p)/(sq-q) if sq!=q else F()
        t=penalties(row)
        values=[dict(A=a,G=g,C=a-g,D=a-t[i],B=a-slope*l) for i,(l,a,g) in enumerate(row)]
        relation=[{arm:(v[arm]>w[arm])-(v[arm]<w[arm]) for arm in ARMS}
                  for i,v in enumerate(values) for w in values[i+1:]]
        out.append(dict(P=p,Q=q,zero=(sq==q),beta=slope,t=t,values=values,relation=relation))
    return out

def h(x):
    return F(1) if x>0 else F(0) if x<0 else F(1,2)

def movement(a,g,lu,lv):
    c=a-g
    assert a and g and c
    change=h(c)-h(a)
    assert bool(change)==(a*g>0 and abs(g)>abs(a))
    if not change:
        return '-'
    old,new=(lu,lv) if a>0 else (lv,lu)
    return 'S' if new<old else 'L' if new>old else 'T'

def evaluate(row,pred,pairs):
    seen=set()
    out=[]
    assert pairs
    for u,v in pairs:
        assert type(u)==type(v)==int and 0<=u<len(row) and 0<=v<len(row) and u!=v
        assert (u,v) not in seen and (v,u) not in seen
        seen.add((u,v))
        a,b=pred['values'][u],pred['values'][v]
        margins={j:a[j]-b[j] for j in ARMS}
        credit={j:h(margins[j]) for j in ARMS}
        assert margins['C']==margins['A']-margins['G']
        lu,lv=row[u][0],row[v][0]
        if lu==lv:
            assert margins['D']==margins['B']==margins['A']
        direction=movement(margins['A'],margins['G'],lu,lv)
        out.append(dict(pair=(u,v),margins=margins,credit=credit,move=direction,
                        d=credit['C']-credit['A'],length='shorter' if lu<lv else 'longer' if lu>lv else 'same'))
    return out

def stats(groups):
    results=[]
    for edges in groups:
        m=len(edges)
        mean={k:avg([e['credit'][k] for e in edges]) for k in ARMS}
        buckets={}
        for key in ('shorter','longer','same'):
            subset=[e for e in edges if e['length']==key]
            if subset:
                buckets[key]={k:avg([e['credit'][k] for e in subset]) for k in 'ACDB'}
        cells={j+z:sum(e['move']==j and e['d']==s for e in edges)
               for j in DIR for z,s in [('+',1),('-',-1)]}
        net={j:F(100*(cells[j+'+']-cells[j+'-']),m) for j in DIR}
        assert sum(net.values())==100*(mean['C']-mean['A'])
        def short(k):
            return avg([e['credit'][k] if e['length']=='shorter' else 1-e['credit'][k]
                        if e['length']=='longer' else F(1,2) for e in edges])
        ds=100*(short('C')-short('A'))
        assert ds==F(100*(cells['S+']+cells['S-']-cells['L+']-cells['L-']),m)
        results.append(dict(m=m,mean=mean,layers=buckets,cells=cells,net=net,short_change=ds))
    return results

def compare(qs,groups,key):
    l,r=key
    n=len(qs)
    d=[q['mean'][l]-q['mean'][r] for q in qs]
    s=sum(d)
    t=sum(v*v for v in d)
    delta=100*s/n
    se=low=high='NA'
    if 'B' not in key:
        se=100*sqrt((t-s*s/n)/(n*(n-1)))
        low,high=float(delta)-1.96*se,float(delta)+1.96*se
    trans=Counter((int(2*e['credit'][r]),int(2*e['credit'][l])) for g in groups for e in g)
    return dict(left=l,right=r,N=n,left_sum=sum(q['mean'][l] for q in qs),right_sum=sum(q['mean'][r] for q in qs),
                sum_d=s,sum_d2=t,up=sum(x>0 for x in d),down=sum(x<0 for x in d),flat=d.count(0),
                delta=delta,se=se,low=low,high=high,
                **{f'n{i}{j}':trans[i,j] for i in range(3) for j in range(3)})

def matched(qs):
    chosen=[q['layers'] for q in qs if {'shorter','longer'}<=q['layers'].keys()]
    out={}
    for k in 'ACDB':
        s,l=[avg([q[z][k] for q in chosen]) for z in ('shorter','longer')]
        out[k]=(s,l,(s+l)/2,(1-s+l)/2)
    for k in ('CA','CD','CB'):
        out[k]=tuple(a-b for a,b in zip(out['C'],out[k[1]]))
    return len(chosen),out
