"""Keyed restoration and exact comparison to published 035 records. Adapted from 036."""
from collections import Counter
from itertools import product
from fractions import Fraction as F
from hashlib import sha256
import math,csv,json

scales=('shared','native')
paths=('g','direct')
states=('both','K','S','none')
labels=('both','a','b','reverse','tie')
folds=(0,1,2,3,'all')
def sign(x):
    return (x>0)-(x<0)

def classify(v):
    a,b,c,d=v
    codes=[1+sign(x) for x in [a,-b,c,-d]]
    def typ(x,y):
        if not x or not y:
            return 'tie'
        return { (1,1):'a',(1,-1):'both',(-1,1):'reverse',(-1,-1):'b'}[sign(x),sign(y)]
    k=int(a>0>b)
    s=int(c>0>d)
    return dict(K=k,S=s,H=k*s,codes=codes,types=[typ(a,b),typ(c,d)],mean=str(F(sum(codes),8)),state=states[3-2*k-s])

def partition(keys,size):
    assert len(keys)==len(set(keys))==4*size
    def order(key):
        b=key.encode()
        return sha256(b'plan-b-035-v1|'+b).digest(),b
    return {k:i//size for i,k in enumerate(sorted(keys,key=order))}

def project(raw):
    def allowed(d):
        return {k:v for k,v in d.items() if k in ('keys','key','hashes','criteria_x','criteria_y','length','tokens')}
    m=json.loads(raw,object_hook=allowed)
    return [(item['key'],tuple(item['hashes']['criteria_'+s] for s in 'xy')) for item in m['keys']],m['length'],m['tokens']

def restore(meta,records,size=256):
    items,length,tokens=meta
    n=size*4
    bykey=partition([k for k,h in items],size)
    assert len(tokens)==len(length)==8*n
    assert all(type(x)==int and x>=0 for x in length+tokens)
    groups=[{z for k,h in items if bykey[k]==f for z in h} for f in range(4)]
    common=[g & set().union(*(groups[:i]+groups[i+1:])) for i,g in enumerate(groups)]
    pool={}
    for i,(key,h) in enumerate(items):
        L=length[8*i:8*i+8]
        assert len(h)==2 and L==L[:2]*4
        fold=bykey[key]
        pool[key]=dict(key=key,fold=fold,L=L[:2],repeat=int(bool(common[fold].intersection(h))),data={})
    models=Counter()
    worst=0
    for row in records:
        q=pool[row['key']]
        m=row['model']
        models[m]+=1
        if m=='A':
            tag=m
        else:
            f,s,a=m.split('_')
            assert f==str(q['fold']) and s in scales and a in ('K','S')
            tag=s+a
        assert tag not in q['data']
        g,d=row['g'],row['direct']
        assert len(g)==len(d)==4
        for x,y in zip(g,d):
            assert type(x)==type(y)==float and math.isfinite(x) and math.isfinite(y)
            assert sign(x)==sign(y) and abs(x-y)<=1e-9*(1+max(abs(x),abs(y)))
            worst=max(worst,abs(x-y))
        c=classify(g)
        assert c==classify(d) and all(row[k]==v for k,v in c.items())
        q['data'][tag]=dict(g=g,direct=d,**c)
    assert models=={'A':n,**{f'{f}_{s}_{a}':size for f,s,a in product(range(4),scales,'KS')}}
    assert all(len(x['data'])==5 for x in pool.values())
    return list(pool.values()),dict(overlap=list(map(len,common)),worst=worst,records=sum(models.values()),per_path=4*sum(models.values()))

def scope(rows,f):
    return [q for q in rows if f=='all' or q['fold']==f or (f=='other' and q['fold']!=2)]

def bits(q,s):
    return tuple(q['data'][s+a][k] for a in 'KS' for k in 'KS')

def rebuild(pool):
    tables={k:[] for k in ('counts','frequency','patterns','cross','transitions','diagnostics','repeat','summary')}
    def matrix(name,s,k,values,axis):
        freq=Counter(values)
        for r,c in product(axis,repeat=2):
            tables[name].append(dict(scale=s,kind=k,row=r,column=c,n=freq[r,c]))
    def shift(q,s):
        a,b,c,d=bits(q,s)
        return c-a,d-b
    base=[]
    for s in scales:
        for j,m in enumerate('KS'):
            matrix('patterns',s,m,[tuple(q['data'][s+a]['types'][j] for a in 'KS') for q in pool],labels)
            matrix('transitions',s,m,[(q['data']['A']['state'],q['data'][s+m]['state']) for q in pool],states)
        matrix('cross',s,'K_by_S',[shift(q,s) for q in pool],[-1,0,1])
        for f in folds:
            rows=scope(pool,f)
            n=len(rows)
            for arm in ('KSA' if s=='shared' else 'KS'):
                rec=[q['data']['A' if arm=='A' else s+arm] for q in rows]
                item=dict(scale='original' if arm=='A' else s,arm=arm,fold=f,n=n)
                for i,m in enumerate('KS'):
                    for v in labels:
                        item[m+'_'+v]=sum(q['types'][i]==v for q in rec)
                    for j,o in enumerate('xy'):
                        for t,k in enumerate(('wrong','tie','correct')):
                            item[m+o+'_'+k]=sum(q['codes'][2*i+j]==t for q in rec)
                item.update(H=sum(q['H'] for q in rec),mean=sum(F(q['mean']) for q in rec)/n)
                tables['counts'].append(item)
            b=[bits(q,s) for q in rows]
            freq=Counter(b)
            names=('KK','KS','SK','SS')
            if f!='all':
                for z in product(range(2),repeat=4):
                    tables['frequency'].append(dict(scale=s,fold=f,**dict(zip(names,z)),n=freq[z]))
            a,x,c,y=map(sum,zip(*b))
            h=[sum(q['data'][s+i]['H'] for q in rows) for i in 'KS']
            up,down,both,neither=[sum((r[1],r[3])==v for r in b) for v in ((0,1),(1,0),(1,1),(0,0))]
            row=dict(scale=s,fold=f,n=n,KK=a,KS=x,SK=c,SS=y,only_S=up,only_K=down,both=both,neither=neither)
            for k in names:
                row['M_'+k]=100*row[k]/n
            for k,v in zip(('delta','C','I','G','R'),(y-x,a-c,y-x+a-c,a-x,a-y)):
                row[k]=100*v/n
            row['ratio']=str(F(y-x,a-x)) if a>x else 'NA'
            se=100*math.sqrt((up+down-(up-down)**2/n)/(n*(n-1)))
            row.update(se=se,lo=row['delta']-1.96*se,hi=row['delta']+1.96*se)
            tables['summary' if f=='all' else 'repeat'].append(row)
            shifts=Counter(shift(q,s)[0] for q in rows)
            dirs=[sum(int(q['data'][s+'S']['codes'][i]==2)-int(q['data'][s+'K']['codes'][i]==2) for q in rows) for i in range(4)]
            base.append(dict(scale=s,fold=f,n=n,KK=a,KS=x,SK=c,SS=y,HK=h[0],HS=h[1],K_up=shifts[1],K_down=shifts[-1],
                             S_up=up,S_down=down,K=c-a,S=y-x,**dict(zip(['Kx','Ky','Sx','Sy'],dirs))))
    matrix('cross','both','shared_by_native',[tuple(shift(q,s)[1] for s in scales) for q in pool],[-1,0,1])
    for state in states:
        rows=[q for q in pool if q['data']['A']['state']==state]
        n=len(rows)
        if n<2:
            continue
        for m in 'SH':
            vec=[(q['data']['sharedS'][m],q['data']['sharedK'][m]) for q in rows]
            l,r=map(sum,zip(*vec))
            z=[x-y for x,y in vec]
            ss=sum(x*x for x in z)
            pp=100*sum(z)/n
            se=100*math.sqrt((ss-sum(z)**2/n)/(n*(n-1)))
            tables['diagnostics'].append(dict(base=state,metric=m,both=vec.count((1,1)),neither=vec.count((0,0)),
                left=l,right=r,left_mean=F(l,n),right_mean=F(r,n),up=z.count(1),down=z.count(-1),same=z.count(0),
                n=n,total=sum(z),squares=ss,pp=pp,se=se,lo=pp-1.96*se,hi=pp+1.96*se,zero=int(se==0)))
    return tables,base

def reconcile(pool,root,info):
    tables,base=rebuild(pool)
    for name,rows in tables.items():
        with (root/(name+'.csv')).open(encoding='utf8') as f:
            ref=list(csv.DictReader(f))
        for i,(x,y) in enumerate(zip(rows,ref,strict=True)):
            assert x.keys()==y.keys(),name
            for k,v in x.items():
                assert (abs(float(y[k])-v)<=1e-8 if isinstance(v,float) else str(v)==y[k]),(name,i,k)
    assert info['overlap']==[8,13,10,11] and info['per_path']==20480 and info['records']==5120
    assert [sum(q['data']['A'][m] for q in pool) for m in 'KSH']==[689,453,408]
    assert [tuple(row[k] for k in ('KK','KS','SK','SS')) for row in base if row['fold']=='all']==[(856,590,835,645),(858,592,837,650)]
    assert [base[4][m] for m in ('HK','HS','S_up','S_down','K_up','K_down')]==[555,607,109,54,35,56]
    for k,values in dict(Sx=[9,-2,-1,-1],Sy=[12,11,11,16],K=[-1,-2,-16,-2]).items():
        assert [row[k] for row in base[:4]]==values
    info['reconstructed']={k:len(v) for k,v in tables.items()}
    return base
