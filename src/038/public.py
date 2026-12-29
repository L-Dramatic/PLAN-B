"""Reconstruct 038 from public counts without NumPy, private scores, or model access."""
import csv,json,math,hashlib,sys,runpy
from pathlib import Path
from fractions import Fraction as F
from itertools import product
from collections import Counter
R=Path('reports/038')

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
        eq(r['lo_star'],float(d)-2.498*se)
        eq(r['hi_star'],float(d)+2.498*se)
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
    assert len(summary)==25
    arms='BMPJL'
    primary=['JB','JM','JP','JL']
    comparisons=primary+['PB','LP']
    guards=load('guard')
    units={}
    for arm in 'A'+arms:
        for f in (['all'] if arm=='A' else ['0','1','2','3','all']):
            row=one(guards,arm=arm,fold=f)
            exact(row,n=160,edges=1777)
            units[arm,f]=F(row['mean'])
            exact(row,total=160*units[arm,f])
            assert 160*units[arm,f]**2<=F(row['squares'])<=F(row['total'])
            if f=='all' and arm!='A':
                assert units[arm,f]==sum(units[arm,str(j)] for j in range(4))/4
    assert [units[h,'all'] for h in 'ABM']==[F(995461721,1773657600),F(84542749747,148987238400),F(1669037549,2979744768)]
    def get(ab,m,f='all'):
        return one(pair,pair=ab,metric=m,fold=f)
    def count(hist,fn):
        c=Counter()
        for bits,n in hist.items():
            c[fn(bits)]+=n
        return c
    def bit(k,s,m):
        return {'K':k,'S':s,'H':k*s}[m]
    joint=read('joint')
    matrices={}
    for f in range(4):
        small=matrix(read('s32'),[x+'_S' for x in arms],f)
        rk=matrix(read('rk'),['R_K','J_K'],f)
        binary(get('JR','K',f),count(rk,lambda z:z[::-1]))
        for ab in comparisons:
            a,b=ab
            j=matrix([x for x in joint if x['pair']==ab],['left_K','left_S','right_K','right_S'],f)
            matrices[ab,f]=j
            assert count(small,lambda z:(z[arms.index(a)],z[arms.index(b)]))==count(j,lambda z:z[1::2])
            for m in 'KSH':
                binary(get(ab,m,f),count(j,lambda z:(bit(*z[:2],m),bit(*z[2:],m))))
    stats={}
    assert len(pair)==(6*13+2)*5
    for row in pair:
        ab,m,f=[row[k] for k in ['pair','metric','fold']]
        a,b=ab
        stats[ab,m,f]=intervals(row,ab in primary and m=='S' and f=='all')
        if m=='IF':
            exact(row,n=160,left=160*units[a,f],right=160*units[b,'all' if b=='A' else f])
        else:
            exact(row,n=1024 if f=='all' else 256,left=F(one(summary,arm=a,fold=f)[m]))
            if b!='R':
                exact(row,right=F(one(summary,arm=b,fold=f)[m]))
            if f=='all':
                for k in ('n','left','right','total','squares','up','down','same','both','neither'):
                    if row[k]!='NA':
                        exact(row,**{k:sum(F(get(ab,m,i)[k]) for i in range(4))})
    assert len(stats)==len(pair)
    exact(get('JR','K'),right=858)
    for r in summary:
        h,f=r['arm'],r['fold']
        n=int(r['n'])
        exact(r,IF=units[h,f])
        for m in ['K','S','H','Kx','Ky','Sx','Sy','Kx_credit','Ky_credit','Sx_credit','Sy_credit','mean']:
            exact(r,**{m+'_rate':F(r[m])/n})
        for m in 'KS':
            assert sum(int(r[m+'_'+k]) for k in ['both','a','b','reverse','tie'])==n and r[m]==r[m+'_both']
        assert F(r['mean'])==sum(F(r[k+'_credit']) for k in ['Kx','Ky','Sx','Sy'])/4
    assert [int(one(summary,arm=h,fold='all')['S']) for h in 'BM']==[650,654]
    trans=read('transitions')
    cross=read('cross')
    for ab in primary:
        for f in ['0','1','2','3','all']:
            hist=sum((Counter(matrices[ab,i]) for i in range(4) if f in (str(i),'all')),Counter())
            changes=count(hist,lambda z:(z[0]-z[2],z[1]-z[3]))
            for k,s in product(range(-1,2),repeat=2):
                exact(one(cross,fold=f,pair=ab,K=k,S=s),n=changes[k,s])
            for m in 'KS':
                line=one(trans,fold=f,pair=ab,material=m)
                r=get(ab,m,f)
                exact(line,up=F(r['up']),down=F(r['down']),net=F(r['total']),PP=F(r['both']))
                assert int(line['OP'])+int(line['UP'])==int(r['up'])
                assert int(line['PO'])+int(line['PU'])==int(r['down'])
                assert sum(int(line[x+y]) for x,y in product('POU',repeat=2))==int(r['n'])
                for d in 'xy':
                    rr=get(ab,m+d,f)
                    exact(line,**{d+'_up':int(rr['up']),d+'_down':int(rr['down']),d+'_net':int(rr['total'])})
                if f=='all':
                    for x,y in product('POU',repeat=2):
                        assert int(line[x+y])==sum(int(one(trans,pair=ab,fold=i,material=m)[x+y]) for i in range(4))
    diag=read('diagnostics')
    for ab in comparisons:
        for layer,ns in [('group',[198,157,669]),('length',[421,603])]:
            parts=[r for r in diag if r['pair']==ab and r['layer']==layer]
            assert [int(r['n']) for r in parts]==ns
            if layer=='group':
                assert [int(parts[0]['n'+str(i)]) for i in range(4)]==[50,54,47,47]
            for r in parts:
                assert sum(int(r['n'+str(i)]) for i in range(4))==int(r['n'])
                intervals(r,False)
                exact(r,left=int(r[ab[0]]),right=int(r[ab[1]]))
            for k in ('n','left','right','up','down','both','neither','total','squares'):
                assert sum(F(r[k]) for r in parts)==F(get(ab,'S')[k])
            for arm in arms:
                assert sum(int(r[arm]) for r in parts)==int(one(summary,arm=arm,fold='all')['S'])
    comp=read('components')
    for h in 'PJL':
        for f in ['0','1','2','3','all']:
            rows={r['feature']:r for r in comp if r['arm']==h and r['fold']==f}
            assert len(rows)==11
            vals={k:float(r['mean']) for k,r in rows.items()}
            for k,r in rows.items():
                eq(vals[k],float(r['total'])/int(r['n']))
                if f=='all':
                    for key in ['total','squares']:
                        expected=math.fsum(float(one(comp,arm=h,fold=i,feature=k)[key]) for i in range(4))
                        assert math.isclose(expected,float(r[key]),abs_tol=1e-8,rel_tol=1e-12)
            for m in 'KS':
                eq(vals[m+'_weak'],vals[m+'_t']-vals[m+'_absC'])
                eq(rows[m+'_energy']['rms'],math.sqrt(vals[m+'_energy']))
            eq(vals['alignment'],vals['offset_square']+vals['response_square'])
            den=vals['K_energy']+vals['S_energy']
            if den:
                eq(rows['alignment']['ratio'],2*vals['alignment']/den)
            else:
                assert rows['alignment']['ratio']=='NA'
    alarm=risk=False
    flags={}
    for ab,m in [('JB','K'),('JB','H'),('JB','IF'),('JR','K'),('JA','IF')]:
        d,v=stats[ab,m,'all']
        a=d< -2
        b=a or (d+2)**2<196**2*v
        flags.update({ab+'_'+m+'_alarm':int(a),ab+'_'+m+'_risk':int(b)})
        alarm|=a
        risk|=b
    results=[]
    for ab in primary:
        d,v=stats[ab,'S','all']
        wins=sum(stats[ab,'S',str(i)][0]>0 for i in range(4))
        weak=d<=0 or d*d<=F('249.8')**2*v
        flags.update({ab+'_wins':wins,ab+'_nonpos':int(d<=0),ab+'_few':int(wins<3),ab+'_lower':int(weak)})
        results.append((d,wins,weak))
    D=min(x[0] for x in results)
    bad=D<2 or any(w<3 or h for d,w,h in results)
    trigger=next(i for i,t in [(2,D<=0),(3,bad),(4,alarm),(5,True)] if t)
    decision=one(read('decision'))
    for ab,(d,_,_) in zip(primary,results):
        eq(decision[ab+'_d'],d)
    eq(decision['D'],D)
    exact(decision,small=int(D<2),blocked=0,nonpos=int(D<=0),unstable=int(bad),passed=int(trigger==5),
          alarm=int(alarm),risk=int(risk),trigger=trigger,**flags)
    return trigger,results

def main():
    assert __debug__
    for name,key in [('manifest','files'),('protocol','frozen')]:
        for p,h in json.loads((R/(name+'.json')).read_bytes())[key].items():
            assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    runpy.run_path('tests/038/synthetic.py',run_name='__main__')
    status=json.loads((R/'checks.json').read_bytes())
    if status.get('blocked'):
        assert status['trigger']==1
        print('BLOCKED, verified delivered hashes and synthetic tests only')
        return
    assert len(load('fit'))==12 and sum(int(r['n']) for r in load('blind'))==38508
    assert sum(int(r['n']) for r in load('gaps'))==33612
    assert hashlib.sha256((R/'protocol.json').read_bytes()).hexdigest()==status['protocol']
    assert len(load('folds'))==8 and len(load('blocks'))==16
    g=audit('g')
    assert audit('direct')==g
    assert g[0]==status['trigger']
    print('PASS public aggregate reconstruction',g)

if __name__=='__main__':
    main()
