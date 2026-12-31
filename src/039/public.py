"""Independent reconstruction from anonymous frequencies only, no Arrow."""
from fractions import Fraction as F
from pathlib import Path
from collections import Counter
from itertools import product
import csv,json,hashlib,math,runpy
R=Path('reports/039')
def load(name):
    with (R/(name+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))
def one(rows,**fields):
    [r]=[x for x in rows if all(x[k]==str(v) for k,v in fields.items())]
    return r
def check(row,**fields):
    for k,v in fields.items():
        if isinstance(v,float):
            assert abs(float(row[k])-v)<=1e-8,(k,row[k],v)
        else:
            assert F(row[k])==v,(k,row[k],v)
def cells(rows,keys,axes,**filters):
    rows=[r for r in rows if all(r[k]==str(v) for k,v in filters.items())]
    freq=Counter({tuple(r[k] for k in keys):int(r['n']) for r in rows})
    assert len(rows)==len(freq) and min(freq.values())>=0 and set(freq)==set(product(*axes))
    return freq
def project(hist,fn):
    c=Counter()
    for k,v in hist.items():
        c[fn(*k)]+=v
    return c
def moment(row,c):
    n=sum(c.values())
    s=sum(i*v for i,v in c.items())
    q=sum(i*i*v for i,v in c.items())
    d=100*s/n
    var=F(n*q-s*s,n*n*(n-1))
    se=math.sqrt(10000*var)
    check(row,n=n,total=s,squares=q,D=d,SE=se,lo=d-1.96*se,hi=d+1.96*se,constant=int(not var))
    return F(100*s,n),var,s
def state(x,y):
    return {('1','-1'):'win',('-1','1'):'reverse',('1','1'):'plus',('-1','-1'):'minus'}.get((x,y),'tie')
def audit():
    V=('-1','0','1')
    types=('win','reverse','plus','minus','tie')
    stats=load('summary')+load('repeat')
    folds=list(range(4))
    moments=load('moments')
    assert len(stats)==20 and len(moments)==70
    directions={}
    nets=[]
    for h in ('A','A0','K','K0'):
        total=Counter()
        for f in folds+['all']:
            if f!='all':
                mat=cells(load('states'),'xyz',[V]*3,condition=h,fold=f)
                assert sum(mat.values())==256
                total.update(mat)
            else:
                mat=total
            r=one(stats,condition=h,fold=f)
            n=sum(mat.values())
            c=project(mat,lambda x,y,z:state(x,y))
            z=project(mat,lambda x,y,z:int(z))
            directions[h,f]=z
            check(r,n=n,positive=z[1],equal=z[0],negative=z[-1],net=z[1]-z[-1],
                x_correct=project(mat,lambda x,y,z:x)['1'],y_correct=project(mat,lambda x,y,z:y)['-1'],
                **{t:c[t] for t in types},win_pct=100*c['win']/n,reverse_pct=100*c['reverse']/n,
                pos_not_win=z[1]-c['win'],neg_not_reverse=z[-1]-c['reverse'],
                zero_g=mat['0','0','0'],equal_nonzero=z[0]-mat['0','0','0'])
            assert 0<=int(r['zero4'])<=int(r['zero_g'])
            if f=='all':
                for k in ('empty_s','empty_v','zero4'):
                    check(r,**{k:sum(int(one(stats,condition=h,fold=i)[k]) for i in folds)})
            def w(x,y,z):
                return int(x=='1' and y=='-1')-int(x=='-1' and y=='1')
            for key,num in mat.items():
                if num and w(*key):
                    assert w(*key)==int(key[2])
            for metric,hist in [('z',z),('w',project(mat,w)),('z-w',project(mat,lambda x,y,z:int(z)-w(x,y,z)))]:
                d,var,s=moment(one(moments,fold=f,condition=h,metric=metric),hist)
                if h=='A' and metric=='z':
                    if f=='all':
                        T,variance=d,var
                    else:
                        nets.append(s)
    for a,b in [('A','A0'),('K','K0'),('A','K')]:
        pair=a+'-'+b
        total=Counter()
        for f in folds+['all']:
            if f!='all':
                m=cells(load('paired'),['left','right'],[V,V],fold=f,pair=pair)
                total.update(m)
            else:
                m=total
            assert project(m,lambda x,y:int(x))==directions[a,f] and project(m,lambda x,y:int(y))==directions[b,f]
            if b!='K':
                moment(one(moments,condition=pair,metric='delta_z',fold=f),project(m,lambda x,y:int(x)-int(y)))
    cum=Counter()
    for f in folds:
        slots=cells(load('slots'),['x','y','base'],[V,V,types],fold=f)
        group=cells(load('bridge'),['retrieval','base'],[types,types],fold=f)
        assert project(slots,lambda x,y,h:(state(x,y),h))==group
        assert sum(group.values())==256
        for (k,b),num in group.items():
            check(one(load('bridge'),fold=f,retrieval=k,base=b),C=num if k==b and b in types[:2] else 0)
        krow=one(stats,condition='K',fold=f)
        check(krow,**{t:sum(group[t,b] for b in types) for t in types})
        base=project(group,lambda k,b:b)
        assert not base['tie']
        # A positive retrieval gap selects Kx. A negative gap selects Ky.
        def actions(x,y,h):
            left=x!='0' and (h=='plus' or h==('win' if x=='1' else 'reverse'))
            right=y!='0' and (h=='minus' or h==('win' if y=='-1' else 'reverse'))
            return left,right
        joint=project(slots,actions)
        a,b=group['win','win'],group['reverse','reverse']
        assert joint[True,True]==a+b
        c=dict(R=int(krow['win']),C=a+b,x=sum(v for (i,j),v in joint.items() if i),
               y=sum(v for (i,j),v in joint.items() if j),aligned=a,reversed=b)
        check(one(load('retrieval'),fold=f),**c)
        cum.update(c)
    check(one(load('retrieval'),fold='all'),**cum)
    btot=Counter()
    for r in load('bridge'):
        btot[r['base']]+=int(r['n'])
    assert btot['win']==837 and btot['reverse']==3 and cum['C']<=min(cum['R']+3,840)
    ds=load('diagnostics')
    for h in ('A','K'):
        for labels in [('1a','1b','2','3'),('near','other')]:
            parts=[one(ds,condition=h,group=v) for v in labels]
            for k in parts[0]:
                if k not in ('group','condition','C','win_pct','reverse_pct'):
                    check(one(stats,condition=h,fold='all'),**{k:sum(int(r[k]) for r in parts)})
            assert sum(int(r['C']) for r in parts)==cum['C']
            for r in parts:
                n=int(r['n'])
                assert n==sum(int(r[t]) for t in types)==sum(int(r[t]) for t in ['positive','equal','negative'])
                check(r,net=int(r['positive'])-int(r['negative']),win_pct=100*int(r['win'])/n,
                      reverse_pct=100*int(r['reverse'])/n)
    group=cells(load('groups'),['group','pattern'],[('1a','1b','2','3'),[f'{i:03b}' for i in range(8)]])
    sizes=project(group,lambda g,b:g)
    assert sizes['1a']==group['1a','000'] in (150,151) and sizes['1a']+sizes['1b']==198
    assert group['1b','000']==0 and group['1b','010'] in (7,8) and sizes['2']==157 and sizes['3']==669
    assert [sum(group[g,f'{i:03b}'] for g in ('1a','1b','2')) for i in range(8)]==[287,11,8,15,12,6,3,13]
    assert [sum(n for (_,p),n in group.items() if p[j]=='1') for j in range(3)]==[642,656,664]
    for h in ('A','K'):
        for g,n in dict(sizes,near=421,other=603).items():
            check(one(ds,condition=h,group=g),n=n)
    aggregate=Counter()
    for z in V:
        tr=cells(load('transitions'),['L','J'],['POU']*2,z=z)
        aggregate.update(tr)
        for h in 'BJL':
            row=one(load('orders'),head=h,z=z)
            assert sum(int(row[t]) for t in 'POU')==directions['A','all'][int(z)]
            if h!='B':
                check(row,**{t:sum(v for k,v in tr.items() if k['LJ'.index(h)]==t) for t in 'POU'})
    assert aggregate['O','P']+aggregate['P','O']==71
    assert sum(n for (l,j),n in aggregate.items() if j=='O')==328
    pos=sum(x>0 for x in nets)
    neg=sum(x<0 for x in nets)
    clear=T*T>196**2*variance
    up=T>=10 and clear and pos>=3
    down=T<=-10 and clear and neg>=3
    first=2 if up else 3 if down else 4
    check(one(load('decision')),first=first,item1=0,item2=int(up),item3=int(down),item4=int(first==4),
          positive_folds=pos,negative_folds=neg,lower_positive=int(clear and T>0),upper_negative=int(clear and T<0),
          T=T,lo=float(T)-196*math.sqrt(variance),hi=float(T)+196*math.sqrt(variance))
    print('PASS aggregate reconstruction',first,T,nets,dict(cum),dict(sizes))
    return first
if __name__=='__main__':
    assert __debug__
    for name,key in [('manifest','files'),('protocol','frozen')]:
        for p,h in json.loads((R/(name+'.json')).read_bytes())[key].items():
            assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    runpy.run_path('tests/039/synthetic.py',run_name='__main__')
    checks=json.loads((R/'checks.json').read_bytes())
    assert hashlib.sha256((R/'protocol.json').read_bytes()).hexdigest()==checks['protocol']
    if checks['blocked']:
        assert checks['first']==1
        print('Blocked, integrity only')
    else:
        assert audit()==checks['first']
