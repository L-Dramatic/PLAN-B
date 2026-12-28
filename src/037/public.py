"""Reconstruct 037 from public counts without NumPy, private scores, or model access."""
import csv,json,math,hashlib,sys,runpy
from pathlib import Path
from fractions import Fraction as F
from itertools import product
from collections import Counter
R=Path('reports/037')

def load(name):
    with (R/(name+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))

def one(rows,**kw):
    [r]=[r for r in rows if all(str(v)==r[k] for k,v in kw.items())]
    return r

def eq(a,b):
    assert abs(float(a)-float(b))<=1e-8,(a,b)

def exact(r,**kw):
    for k,v in kw.items():
        assert F(r[k])==v,(k,r[k],v)

def matrix(rows,keys,f):
    block=[r for r in rows if r['fold']==str(f)]
    cells={tuple(int(row[k]) for k in keys):int(row['n']) for row in block}
    assert len(cells)==len(block)==2**len(keys)
    assert set(cells)==set(product(range(2),repeat=len(keys))) and min(cells.values())>=0 and sum(cells.values())==256
    return cells

def intervals(r,star):
    n=int(r['n'])
    x,y,s,q=map(F,[r[k] for k in ['left','right','total','squares']])
    assert x-y==s and q>=s*s/n and n>1
    assert sum(int(r[k]) for k in ('up','down','same'))==n
    if r['both']!='NA':
        p,m,u,v=[int(r[k]) for k in ['up','down','both','neither']]
        assert min(p,m,u,v)>=0 and p+u==x and m+u==y and sum([p,m,u,v])==n and p+m==q
        var=(p*(1-s/n)**2+m*(1+s/n)**2+(u+v)*(s/n)**2)/(n*(n-1))
    else:
        var=(n*q-s*s)/(n*n*(n-1))
    d=100*s/n
    se=math.sqrt(10000*var)
    exact(r,constant=int(se==0))
    for k,val in [('pp',d),('se',se),('lo',float(d)-1.96*se),('hi',float(d)+1.96*se)]:
        eq(r[k],val)
    if star:
        eq(r['lo_star'],float(d)-2.2414*se)
        eq(r['hi_star'],float(d)+2.2414*se)
    else:
        assert r['lo_star']==r['hi_star']=='NA'
    return d,var

def binary(r,hist):
    exact(r,n=sum(hist.values()),up=hist[1,0],down=hist[0,1],both=hist[1,1],neither=hist[0,0],
          total=hist[1,0]-hist[0,1],squares=hist[1,0]+hist[0,1])

def audit(path):
    def read(name):
        return [r for r in load(name) if r['path']==path]
    pair=read('paired')
    moments=read('moments')
    for full,reduced in zip(pair,moments,strict=True):
        assert all(full[k]==v for k,v in reduced.items())
    summary=read('summary')+read('repeat')
    assert len(summary)==15
    guards=load('guard')
    units={}
    for arm in 'ABMX':
        for f in (['all'] if arm=='A' else ['0','1','2','3','all']):
            row=one(guards,arm=arm,fold=f)
            exact(row,n=160,edges=1777)
            units[arm,f]=F(row['mean'])
            if f=='all' and arm!='A':
                assert units[arm,f]==sum(units[arm,str(j)] for j in range(4))/4
    assert units['A','all']==F(995461721,1773657600) and units['B','all']==F(84542749747,148987238400)
    keys=[a+'_'+m for a,m in product('BMX','KS')]
    J=[matrix(read('joint'),keys,f) for f in range(4)]
    K=[matrix(read('rk'),['R_K','M_K'],f) for f in range(4)]
    for f in range(4):
        small=matrix(read('s8'),['B_S','M_S','X_S'],f)
        for bit,n in small.items():
            assert n==sum(z for v,z in J[f].items() if v[1::2]==bit)
    def count(hist,fn):
        c=Counter()
        for bits,n in hist.items():
            c[fn(bits)]+=n
        return c
    def bit(bits,arm,m):
        a,b=bits[2*'BMX'.index(arm):2*'BMX'.index(arm)+2]
        return {'K':a,'S':b,'H':a*b}[m]
    def get(ab,m,f='all'):
        return one(pair,pair=ab,metric=m,fold=f)
    for f in ['0','1','2','3','all','other']:
        ids=[i for i in range(4) if f=='all' or f==str(i) or f=='other' and i!=2]
        j=sum((Counter(J[i]) for i in ids),Counter())
        rk=sum((Counter(K[i]) for i in ids),Counter())
        assert sum(rk.values())==sum(j.values())==256*len(ids)
        assert count(rk,lambda v:v[1])==count(j,lambda v:v[2])
        binary(get('MR','K',f),count(rk,lambda v:v[::-1]))
        for ab in ('MB','MX','XB'):
            a,b=ab
            for m in ('K' if f=='other' else 'KSH'):
                binary(get(ab,m,f),count(j,lambda v:(bit(v,a,m),bit(v,b,m))))
            c=count(j,lambda v:tuple(bit(v,a,m)-bit(v,b,m) for m in 'KS'))
            for k,s in product(range(-1,2),repeat=2):
                exact(one(read('cross'),fold=f,pair=ab,K=k,S=s),n=c[k,s])
        if f=='other':
            continue
        for arm in 'BMX':
            line=one(summary,arm=arm,fold=f)
            n=256*len(ids)
            exact(line,n=n,IF=units[arm,f])
            for m in 'KSH':
                z=count(j,lambda v:bit(v,arm,m))[1]
                exact(line,**{m:z,m+'_rate':F(z,n)})
            for m in 'KS':
                assert sum(int(line[m+'_'+k]) for k in ['both','a','b','reverse','tie'])==n
                assert line[m]==line[m+'_both']
                for k in ('x','y','x_credit','y_credit'):
                    assert F(line[m+k])/n==F(line[m+k+'_rate'])
            assert sum(F(line[m+'_credit']) for m in ('Kx','Ky','Sx','Sy'))/4==F(line['mean'])
        for ref,m in product('BX','KS'):
            ab='M'+ref
            r=one(read('transitions'),fold=f,pair=ab,material=m)
            p=get(ab,m,f)
            assert sum(int(r[x+y]) for x,y in product('POU',repeat=2))==n
            up=int(r['OP'])+int(r['UP'])
            down=int(r['PO'])+int(r['PU'])
            exact(r,n=n,up=up,down=down,net=up-down)
            exact(p,up=up,down=down,both=int(r['PP']),total=up-down)
            assert 0<=int(r['together'])<=min(int(r['weak_up']),int(r['strong_down']))
            for side in 'xy':
                exact(get(ab,m+side,f),up=int(r[side+'_up']),down=int(r[side+'_down']))
    exact(one(summary,arm='B',fold='all'),K=837,S=650,H=612)
    exact(get('MR','K'),right=858)
    stats={}
    for r in pair:
        a,b=r['pair']
        f=r['fold']
        m=r['metric']
        star=f=='all' and m=='S' and r['pair'] in ('MB','MX')
        stats[r['pair'],m,f]=intervals(r,star)
        if m=='IF':
            exact(r,n=160,left=units[a,f]*160,right=units[b,'all' if b=='A' else f]*160)
        elif f!='other':
            exact(r,left=F(one(summary,arm=a,fold=f)[m]))
            if b!='R':
                exact(r,right=F(one(summary,arm=b,fold=f)[m]))
    assert len(stats)==len(pair)==5*(3*13+2)+4
    for layer in ('target','length'):
        for ab in ('MB','MX'):
            parts=[r for r in read('diagnostics') if r['pair']==ab and r['layer']==layer]
            assert sorted(int(r['n']) for r in parts)==([151,873] if layer=='target' else [421,603])
            for r in parts:
                intervals(r,False)
                exact(r,left=int(r['M']),right=int(r[ab[1]]))
            for k in ('n','left','right','up','down','both','neither','total','squares'):
                assert sum(F(r[k]) for r in parts)==F(get(ab,'S')[k])
            for arm in 'BMX':
                assert sum(int(r[arm]) for r in parts)==int(one(summary,arm=arm,fold='all')['S'])
    for ab in ('MB','MX'):
        for f in ('all','0','1','2','3'):
            sums={}
            for feat in ('t','absC','weak'):
                row=one(read('components'),fold=f,pair=ab,feature=feat)
                sums[feat]=F(row['total'])
                assert sums[feat]/int(row['n'])==F(row['mean'])==F(row['left_mean'])-F(row['right_mean'])
            assert sums['weak']==sums['t']-sums['absC']
    # Rebuild thresholds using squared rational comparisons, not rounded endpoints.
    decision=one(read('decision'))
    alarm=risk=False
    for ab,m in [('MB','K'),('MB','H'),('MB','IF'),('MR','K'),('MA','IF')]:
        d,v=stats[ab,m,'all']
        a=d< -2
        b=a or (d+2)**2<196**2*v
        exact(decision,**{ab+'_'+m+'_alarm':int(a),ab+'_'+m+'_risk':int(b)})
        alarm|=a
        risk|=b
    results=[]
    for ab in ('MB','MX'):
        d,v=stats[ab,'S','all']
        wins=sum(stats[ab,'S',str(i)][0]>0 for i in range(4))
        weak=d<=0 or d*d<=F('224.14')**2*v
        eq(decision['d'+ab[1]],d)
        exact(decision,**{'wins_'+ab[1]:wins,'nonpos_'+ab[1]:int(d<=0),'few_'+ab[1]:int(wins<3),'lower_'+ab[1]:int(weak)})
        results.append((d,wins,weak))
    D=min(x[0] for x in results)
    trigger=next(i for i,t in [(2,D<=0),(3,D<2 or any(w<3 or h for d,w,h in results)),(4,alarm),(5,True)] if t)
    eq(decision['D'],D)
    exact(decision,small=int(D<2),alarm=int(alarm),risk=int(risk),trigger=trigger)
    return trigger,results

def main():
    assert __debug__
    for name,key in [('manifest','files'),('protocol','frozen')]:
        for p,h in json.loads((R/(name+'.json')).read_bytes())[key].items():
            assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    runpy.run_path('tests/037/synthetic.py',run_name='__main__')
    status=json.loads((R/'checks.json').read_bytes())
    if status.get('blocked'):
        assert status['trigger']==1
        print('BLOCKED, verified delivered hashes and synthetic tests only')
        return
    assert len(load('fit'))==8 and sum(int(r['n']) for r in load('blind'))==25672
    assert sum(int(r['n']) for r in load('gaps'))==22408
    g=audit('g')
    assert audit('direct')==g
    print('PASS public aggregate reconstruction',g)

if __name__=='__main__':
    main()
