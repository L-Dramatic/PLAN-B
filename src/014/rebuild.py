"""Read-only verifier from published 012, 013 and 014 shards. No private imports."""
import sys,csv,io,re
from collections import defaultdict
from pathlib import Path
from fractions import Fraction as F
from itertools import product
from math import floor
from decimal import Decimal,localcontext
sys.path.append('src/013')
from hull import optimum

CELLS = ['H4','A4','H1','A1']
KEY = ['cell','qid','seed','side']
NAMES = ['G','F','Q','Q1','D_F','D_Q1','D_Q']
MAP = {'M_'+'_'.join(v):['G']+['G' if x=='G' else 'P4_'+x for x in v]
       for v in product(['G','F','Q1','Q'],repeat=3)}
VALUES = 'W G Z_R X_R X_K V_K V_Q1 V_R D dv dx dz fast tie slow offset reverse'.split()
BANDS = ['4','5-8','9-16','17-31','32']


def pct(x):
    if x=='NA':
        return x
    with localcontext() as ctx:
        ctx.prec=60
        return format(Decimal(x.numerator)*100/Decimal(x.denominator),'.6f')


def read_rows(path):
    with path.open(encoding='utf8',newline='') as file:
        return list(csv.DictReader(file))


def load(root,c):
    output = []
    qs = None
    for b in range(4):
        name = f'{c}-b{b}.csv'
        old,ref,new = [read_rows(p/'repeat'/name) for p in (Path('reports/012'),Path('reports/013'),root)]
        if qs is None:
            qs = sorted({x['qid'] for x in old})
        assert len(qs)==30 and all(re.fullmatch('[a-f0-9]{16}',q) for q in qs)
        keys = [[c,q,str(s),a] for q in qs for s in range(25*b,25*b+25) for a in 'AB']
        for x,y,z,key in zip(old,ref,new,keys,strict=True):
            assert [x[k] for k in KEY]==[y[k] for k in KEY]==[z[k] for k in KEY]==key
            assert y['W']==x['W']==z['W'] and x['n']==y['n']==z['n'] and x['verified']=='1'
            t = {k:int(v) for k,v in z.items() if k not in KEY}
            w,n,v,u,kz = (t[k] for k in ('W','n','K_V','K_X','K_Z'))
            tau = [t['tau'+k] for k in '1234']
            assert 4<=n<=32 and w>0 and min(tau)>=0 and v==sum(tau)
            assert sum(i*a for i,a in enumerate(tau,1))==w+u and kz==4*v+w+u
            assert 0<=20*u<=w and 1<=t['peak']<=4 and tau[t['peak']-1]>0 and not sum(tau[t['peak']:])
            assert t['necessary']==t['winner']==t['matched']==1
            assert t['over']==t['dominance']==t['loss_bound']==0
            assert n<=t['finished']==n+t['unused'] and t['issued']==t['finished']+t['cancelled']<=min(n+1,32)
            assert u==t['waste']+t['cancel_work'] and min(t['waste'],t['cancel_work'],t['cancelled'])>=0
            fields = {**x,**y}
            gz,gv,rz,rv,rx,qv = [int(fields[k]) for k in ('G_Z','G_V','R_Z','R_V','R_X','Q1_V')]
            assert qv<=v<=rv<=gv and gz==4*gv+w and rz==4*rv+w+rx
            assert 41*max(0,kz-gz)<=gz and 0<=20*rx<=w
            rec = dict(cell=c,qid=key[1],seed=int(key[2]),side=key[3],n=n,W=w,G=gz,Z_R=rz,X_R=rx,
                       X_K=u,V_K=v,V_Q1=qv,V_R=rv,D=v-qv,dv=rv-v,dx=u-rx,dz=kz-rz,
                       fast=int(kz<rz),tie=int(kz==rz),slow=int(kz>rz),
                       offset=int(rv>v and kz>=rz),reverse=int(rv>v and kz>rz))
            rec['d'] = int(y['d'])
            assert 1<=rec['d']<=4
            for method in NAMES+['P4_F','P4_Q1','P4_Q']:
                rec[method+'_pair'] = (int(fields[method+'_X']),int(fields[method+'_Z']))
            output.append(rec)
    return sorted(output,key=lambda r:(r['qid'],r['seed'],r['side']))


def summary(rows):
    t = {k:sum(r[k] for r in rows) for k in VALUES}
    assert t['dx']-4*t['dv']==t['dz'] and t['fast']+t['tie']+t['slow']==len(rows)
    return dict(rows=len(rows),**t)


def points(rows):
    # The 64 mappings are sums over pilot buckets, not simulated actions.
    buckets = defaultdict(list)
    for row in rows:
        buckets[row['d']].append(row)
    data = {}
    for m in NAMES+['P4_F','P4_Q1','P4_Q']:
        for d in range(1,5):
            values = [r[m+'_pair'] for r in buckets[d]]
            data[m,d] = tuple(map(sum,zip(*values))) if values else (0,0)
    return {m:tuple(map(sum,zip(*(data[a,i] for i,a in enumerate(MAP.get(m,[m]*4),1)))))
            for m in NAMES+list(MAP)}


def evaluate(c,group,t,prices,baseline):
    G,x = t['G'],t['X_R']
    b = optimum(list(prices),prices,x)
    old = baseline[group]
    assert all(str(v)==old[k] for k,v in b.items())
    assert (G,x,t['Z_R'])==tuple(int(old[k]) for k in ['G','cap','R'])
    B = b['Z']
    assert F(old['J'])==(B-t['Z_R'])/G
    Lq = t['W']+4*t['V_Q1']
    Lk = Lq+4*t['D']
    Z = t['Z_R']+t['dz']
    assert Z==Lk+t['X_K']
    uq = (B-Lq)/G
    cost = F(4*t['D'],G)
    spent = F(t['X_K'],G)
    uk = uq-cost
    jk = uk-spent
    ur = uk-F(4*t['dv'],G)
    assert ur<=uk<=uq and jk==(B-Z)/G and ur==(B-t['Z_R']+x)/G
    lim = (uq-F(1,100))*G/4
    assert (uk<F(1,100))==(t['D']>=floor(lim)+1)
    result = dict(cell=c,subset=group,**t,i=b['i'],j=b['j'],p=b['p'],q=b['q'],
                  B=B,L_Q1=Lq,L_K=Lk,Z_K=Z,T_K=F(Z,5),critical=lim,first_excluded=floor(lim)+1,
                  within=t['X_K']<=x,below=uk<F(1,100),positive=uk>0)
    for name,r in dict(U_Q1=uq,U_K=uk,U_R=ur,clock_cost=cost,work_cost=spent,J_K=jk,
                       X_ratio=F(t['X_K'],x) if x else 'NA').items():
        result[name] = r
        result[name+'_pct'] = pct(r)
    return result


def strata(c,rows,out,G):
    for kind in ('n','qid'):
        parts = defaultdict(list)
        if kind=='n':
            for k in BANDS:
                parts[k]
        for r in rows:
            band = BANDS[sum(r['n']>v for v in (4,8,16,31))]
            parts[r['qid'] if kind=='qid' else band].append(r)
        for name,part in parts.items():
            t = summary(part)
            item = dict(cell=c,kind=kind,value=name,**t)
            for k in ('D','dv','dx','dz'):
                ratio = F(t[k]*(4 if k in ('D','dv') else 1),G)
                item[k+'_share'] = ratio
                item[k+'_pct'] = pct(ratio)
            out['strata'].append(item)


def examples(c,rows,out):
    for field in ('D','dv','dx','dz','offset','reverse'):
        for sign in ([1] if field in ('offset','reverse') else [-1,0,1]):
            part = [r for r in rows if (r[field]>0)-(r[field]<0)==sign]
            for sel in ['first','extreme']:
                rec = (part[0] if sel=='first' else max(part,key=lambda x:abs(x[field] if field not in ('offset','reverse') else x['dz']))) if part else {}
                out['examples'].append(dict(cell=c,metric=field,sign=sign,selection=sel,rows=len(part),
                    **{k:rec.get(k,'NA') for k in KEY[1:]+['n']+VALUES},Z_K=rec['Z_R']+rec['dz'] if rec else 'NA'))


def build(root):
    assert __debug__
    assert {f.name for f in (root/'repeat').glob('*.csv')}=={f'{c}-b{b}.csv' for c in CELLS for b in range(4)}
    out = defaultdict(list)
    for c in CELLS:
        base = {r['subset']:r for r in read_rows(Path('reports/013/mixtures.csv')) if r['cell']==c and r['level']=='B3'}
        assert len(base)==33
        rows = load(root,c)
        assert len(rows)==6000
        full = points(rows)
        main = evaluate(c,'all',summary(rows),full,base)
        if c=='H4':
            assert (main['G'],main['Z_R'],main['X_R'],main['L_Q1'])==(1990216562,1919603200,10018942,1892535418)
            assert main['critical']==F(202588632471537,289864600) and main['first_excluded']==698908
            assert (main['D']>=698908)==main['below']
        groups = []
        parts = {s:[r for r in rows if r['side']==s] for s in 'AB'}
        by = defaultdict(list)
        for r in rows:
            by[r['qid']].append(r)
        for s,part in parts.items():
            groups.append(evaluate(c,s,summary(part),points(part),base))
        for k,part in by.items():
            assert len(part)==200
            one = points(part)
            rest = {m:tuple(a-b for a,b in zip(v,one[m])) for m,v in full.items()}
            t = summary([r for r in rows if r['qid']!=k])
            groups.append(evaluate(c,'omit'+k,t,rest,base))
        out['subsets'].extend([main]+groups)
        lo = [z['U_K'] for z in groups[2:]]
        out['decision'].append(dict(**main,side_A=groups[0]['U_K'],side_B=groups[1]['U_K'],
              loo_min=min(lo),loo_max=max(lo),loo_positive=sum(v>0 for v in lo),
              stable_possible=all(z['positive'] for z in groups),
              excluded=main['below'] if c=='H4' else 'NA'))
        strata(c,rows,out,main['G'])
        examples(c,rows,out)
    return out


def encode(rows):
    f = io.StringIO(newline='')
    w = csv.DictWriter(f,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


if __name__=='__main__':
    root = Path('reports/014')
    results = build(root)
    for key,records in results.items():
        assert encode(records)==(root/(key+'.csv')).read_bytes(),key
    print('Exact public match',len(results),'H4 excluded',results['decision'][0]['excluded'])
