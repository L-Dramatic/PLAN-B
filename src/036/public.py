"""Standalone numerical audit of aggregate evidence only."""
import hashlib,json,csv,math
from pathlib import Path
from fractions import Fraction
from itertools import product
R=Path('reports/036')

def same(x,y):
    if y=='NA':
        assert x=='NA'
    else:
        assert abs(float(x)-float(y))<=1e-8,(x,y)

def check(row,n,p,m):
    assert 0<=p and 0<=m and p+m<=n
    s=p-m
    assert (row['net'],row['squares'],row['n'])==(s,p+m,n)
    mu=Fraction(s,n) if n else None
    same(row['E'],100*mu if n else 'NA')
    if n>1:
        v=(p*(1-mu)**2+m*(1+mu)**2+(n-p-m)*mu**2)/(n*(n-1))
        se=math.sqrt(v*10000)
        same(row['se'],se)
        same(row['lo'],float(mu*100)-1.96*se)
        same(row['hi'],float(mu*100)+1.96*se)
        assert row['constant']==int(not v)
    else:
        assert all(row[k]=='NA' for k in ('se','lo','hi','constant'))

def one(rows,**keys):
    [item]=[r for r in rows if all(str(r[k])==str(v) for k,v in keys.items())]
    return item

def audit(T,real=True):
    sets={r['scale']:r for r in T['sets']}
    a,b=sets['shared'],sets['native']
    assert a['common']==b['common'] and a['union']==b['union']==a['T']+b['T']-a['common']
    for r in [a,b]:
        assert max(0,r['V']+r['J']-r['U'])<=r['T']<=min(r['J'],r['V'])
        assert r['T']<=r['wide']<=r['J'] and r['T']==r['Ta']+r['Tb']==r['exclusive']+r['common']
        assert r['V']==r['Va']+r['Vb'] and 0<=r['common']<=r['T']
    if real:
        assert (a['U'],a['J'],a['Va'],a['Vb'])==(325,171,172,117) and a['wide']>=138
        assert (b['U'],b['J'],b['V'])==(319,168,283) and 132<=b['T']<=168
    assert sum(x['n'] for x in T['outside'])==a['J']-a['T']
    assert sum(x['common_wrong'] for x in T['outside'])==a['wide']-a['T']
    total=one(T['summary'],path='g',scale='shared',arm='S',mode='raw')['n']
    assert not real or total==1024
    def summary(path,scale,arm,mode):
        return one(T['summary'],path=path,scale=scale,arm=arm,mode=mode)
    assert len(T['summary'])==26 and len(T['repeat'])==104 and len(T['moments'])==130
    for data in T['summary']:
        id={k:data[k] for k in ('path','scale','arm','mode')}
        sub=[one(T['repeat'],**id,fold=f) for f in range(4)]
        pop=sets[data['scale']]
        assert data['T']==pop['common' if data['mode']=='common' else 'T']
        for k in ('n','T','plus','minus','zero_n','inside_zero','net','squares'):
            assert sum(x[k] for x in sub)==data[k]
        for r in [data]+sub:
            n=r['n']
            t=r['T']
            assert n==(total if r['fold']=='all' else total//4)
            assert n>=t>=r['squares'] and r['inside_zero']==t-r['squares'] and r['outside']==n-t
            assert r['zero_n']==r['outside']+r['inside_zero']
            same(r['coverage'],100*t/n)
            same(r['conditional'],100*r['net']/t if t else 'NA')
            for rec in [r,one(T['moments'],**id,fold=r['fold'])]:
                check(rec,n,r['plus'],r['minus'])
            ref=one(T['summary'] if r['fold']=='all' else T['repeat'],**dict(id,mode='raw'),fold=r['fold'])
            assert r['plus']<=ref['plus'] and r['minus']<=ref['minus']
    for x in T['sensitivity']:
        s=summary(x['path'],x['scale'],x['arm'],'raw')
        assert x['T']==s['T']==x['correct']+x['reverse']+x['equal']
        assert x['correct']==s['plus']+x['correct_block'] and x['reverse']==s['minus']+x['reverse_block']
        assert max(x[k] for k in ('true_edge','reverse_edge','cd','any_slot'))<=x['near']<=x['T']
    for r in T['transitions']:
        assert sum(r[i+'_'+j] for i,j in product('POU',repeat=2))==r['n']
        assert r['ordered']==r['O_P']-r['P_O'] and r['unordered']==r['U_P']-r['P_U']
        assert r['O']==r['U_P']+r['U_O']-r['P_U']-r['O_U']
        assert r['drift']==r['P_O']+r['U_O']-r['O_P']-r['O_U']
        assert r['gain']==r['ordered']+r['unordered']==r['O']-r['drift']
        ds=one(T['directions'],scale=r['scale'],fold=r['fold'])
        assert ds[r['material']]==r['gain']
    for r in T['directions']:
        for k in ('Kx','Ky','Sx','Sy','K','S','H'):
            assert r[k]==r[k+'_up']-r[k+'_down']
        sl=[one(T['cost'],scale=r['scale'],fold=r['fold'],S_K=x,S_S=y) for x,y in product(range(2),repeat=2)]
        for z in sl:
            assert z['n']==z['up']+z['down']+z['both']+z['neither'] and z['net']==z['up']-z['down']
        for k,t in [('K','net'),('K_up','up'),('K_down','down'),('n','n')]:
            assert r[k]==sum(z[t] for z in sl)
        assert sl[1]['n']==r['S_up'] and sl[2]['n']==r['S_down']
        if real and r['scale']=='shared' and r['fold']=='all':
            assert [z['net'] for z in sl]==[-16,4,-8,-1]
        if real and r['fold']!='other':
            base=one(T['baseline'],scale=r['scale'],fold=r['fold'])
            for k in ('K','S','Kx','Ky','Sx','Sy','K_up','K_down','S_up','S_down','n'):
                assert base[k]==r[k]
            assert base['SK']-base['KK']==r['K'] and base['SS']-base['KS']==r['S']
    for scale in ('shared','native'):
        for f in ('all','other'):
            r=one(T['directions'],scale=scale,fold=f)
            for k in r.keys()-{'scale','fold'}:
                assert sum(one(T['directions'],scale=scale,fold=i)[k] for i in range(4) if f=='all' or i!=2)==r[k]
        if real:
            b0=one(T['baseline'],scale=scale,fold='all')
            assert [b0[k] for k in ('KK','KS','SK','SS')]==([856,590,835,645] if scale=='shared' else [858,592,837,650])
    branch=[]
    for path in ['g','direct']:
        g=summary(path,'shared','S','raw')
        heads=[x for x in T['heads'] if x['path']==path]
        assert sum(x['n'] for x in heads)==a['T']
        for arm in 'KS':
            assert sum(x['n']*x['B'+arm] for x in heads)==summary(path,'shared',arm,'raw')['plus']
        for layer in ('length','relative','criterion','side','A','fold'):
            rows=[x for x in T['strata'] if x['path']==path and x['layer']==layer]
            assert sum(x['n'] for x in rows)==(a['T'] if layer=='side' else total)
            for k in ('T','plus','minus','net'):
                assert sum(x[k] for x in rows)==g[k]
            for x in rows:
                assert x['zero_n']==x['n']-x['squares'] and x['n']>=x['T']>=x['squares']
                check(x,x['n'],x['plus'],x['minus'])
                same(x['conditional'],100*x['net']/x['T'] if x['T'] else 'NA')
                same(x['contribution'],100*x['net']/total)
                if layer=='side':
                    assert x['T']==a['T'+x['label']]
                if layer=='fold':
                    row=one(T['repeat'],path=path,scale='shared',arm='S',mode='raw',fold=x['label'])
                    assert all(x[k]==row[k] for k in ('T','plus','minus','n'))
        def sub(layer,label):
            return one(T['strata'],path=path,layer=layer,label=label)['net']
        wins=sum(sub('fold',str(i))>0 for i in range(4))
        stress=summary(path,'shared','S','stress')['E']
        native=summary(path,'native','S','common')['E']
        far=summary(path,'shared','S','far')['E']
        x,y,c=sub('side','a'),sub('side','b'),sub('length','close')
        decision=one(T['decision'],path=path)
        e=100*g['net']/total
        lo=g['lo']
        for k,value in dict(e=e,lo=lo,wins=wins,stress=stress,native=native,far=far,a=x,b=y,close=c,
                nonpositive=e<=0,small=0<e<3,interval=lo<=0,folds=wins<3,weak_stress=stress<=0,
                weak_native=native<=0,weak_far=far<=0,weak_a=x<=0,weak_b=y<=0,weak_close=c<=0).items():
            same(decision[k],value)
        step=next(i for i,hit in [(2,e<=0),(3,e<3 or lo<=0 or wins<3),(4,min(stress,native,far,x,y,c)<=0),(5,True)] if hit)
        assert decision['own']==step
        branch.append(step)
    trigger=min(branch[0],4 if branch[1]!=5 else 5)
    assert one(T['decision'],path='direct')['trigger']==branch[1]
    assert one(T['decision'],path='g')['direct_fail']==int(branch[1]!=5)
    assert one(T['decision'],path='g')['trigger']==trigger
    return trigger

def load():
    def conv(v):
        if v=='NA':
            return v
        try:
            return int(v)
        except ValueError:
            try:
                return float(v)
            except ValueError:
                return v
    out={}
    for p in R.glob('*.csv'):
        with p.open(encoding='utf8') as f:
            out[p.stem]=[{k:conv(v) for k,v in row.items()} for row in csv.DictReader(f)]
    return out

if __name__=='__main__':
    assert __debug__
    for name,key in [('manifest','files'),('protocol','frozen')]:
        for p,h in json.loads((R/(name+'.json')).read_bytes())[key].items():
            assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    T=load()
    print('PASS aggregate audit, trigger',audit(T),T['sets'],T['decision'][0])
