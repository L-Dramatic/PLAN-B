"""Public-only verification. Python 3.11+, no local clock, old cache or device dependency."""
from fractions import Fraction as F
from pathlib import Path
from itertools import combinations
from math import sqrt
import csv,json,sys,hashlib,subprocess
R=Path('reports/031')

def table(n):
    with (R/(n+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))

def load(n):
    return json.loads((R/(n+'.json')).read_bytes())

def interval(s,t,n):
    mean=s/n
    se=sqrt((t-s*s/n)/(n*(n-1)))
    return mean,se,float(mean)-1.96*se,float(mean)+1.96*se

def verify():
    assert __debug__
    files=load('manifest')['files']
    for k,h in files.items():
        assert hashlib.sha256(Path(k).read_bytes()).hexdigest()==h
    cfg=load('protocol')
    assert cfg['frozen'].items()<=files.items()
    checks=load('checks')
    assert checks['execution_ok'] and checks['protocol_sha']==files['reports/031/protocol.json']
    subprocess.run([sys.executable,'-B','tests/031/synthetic.py'],check=True)
    arms=checks['arms']
    assert checks['old']['previous_first']==3 and checks['edges']==1777
    n=160
    results={}
    for x in table('summary'):
        l,r=x['left'],x['right']
        key=l+r
        v={k:F(y) for k,y in x.items() if k not in ('left','right') and y!='NA'}
        assert v['N']==v['up']+v['down']+v['flat']==n
        assert v['left_sum']==F(arms[l]['mean'])*n and v['right_sum']==F(arms[r]['mean'])*n
        assert v['sum_d']==v['left_sum']-v['right_sum']
        assert v['delta']==100*v['sum_d']/n
        assert sum(v[f'n{i}{j}'] for i in range(3) for j in range(3))==1777
        assert sum(v[f'n1{i}'] for i in range(3))==arms[r]['ties']
        assert sum(v[f'n{i}1'] for i in range(3))==arms[l]['ties']
        if 'B' in key:
            assert x['se']==x['high']==x['low']=='NA'
        else:
            mean,se,low,high=interval(100*v['sum_d'],10000*v['sum_d2'],n)
            assert mean==v['delta']
            assert all(abs(float(v[k])-y)<=1e-8 for k,y in zip(('se','low','high'),(se,low,high)))
        results[key]=v
    assert set(results)=={'CA','CD','CB','DA','BA'}
    ca=results['CA']
    assert ca['delta']==F(31120987,11286912)
    assert ca['delta']>=2 and ca['low']<=0
    assert ca['delta']==results['CD']['delta']+results['DA']['delta']==results['CB']['delta']+results['BA']['delta']
    moves={x['direction']:{k:F(y) for k,y in x.items() if k!='direction'} for x in table('moves')}
    assert set(moves)==set('SLT')
    assert sum(x['correct'] for x in moves.values())==ca['n02']==347
    assert sum(x['damage'] for x in moves.values())==ca['n20']==320
    assert sum(x['net_pp'] for x in moves.values())==ca['delta']
    for x in moves.values():
        assert x['correct_pp']-x['damage_pp']==x['net_pp']
    def mass(k):
        return moves[k]['correct_pp']+moves[k]['damage_pp']
    cross={}
    for x in table('moments'):
        i,j=x['x'],x['y']
        assert int(x['N'])==n and F(x['sum_x'])==n*moves[i]['net_pp'] and F(x['sum_y'])==n*moves[j]['net_pp']
        cross[i,j]=cross[j,i]=F(x['sum_xy'])
    for count in [1,2,3]:
        for names in combinations('SLT',count):
            s=sum(n*moves[j]['net_pp'] for j in names)
            t=sum(cross[i,j] for i in names for j in names)
            mu,se,lo,hi=interval(s,t,n)
            if count==3:
                assert s==100*ca['sum_d'] and t==10000*ca['sum_d2']
                assert abs(se-float(ca['se']))<=1e-8
            if count==1 or names in [('L','T'),('S','L','T')]:
                print(''.join(names),'pp, SE, interval',float(mu),se,lo,hi)
    matched={}
    sample=set()
    for row in table('matched'):
        sample.add(int(row['N']))
        k=row['arm']
        s,l,a,b=(F(row[key]) for key in ('shorter','longer','equal_accuracy','choose_long'))
        assert 2*a==s+l and 2*b==int(len(k)==1)-s+l
        matched[k]=(s,l,a,b)
    assert len(sample)==1 and 117<=min(sample)<=n
    for key in ('CA','CD','CB'):
        assert matched[key]==tuple(x-y for x,y in zip(matched['C'],matched[key[1]]))
    [decision]=table('decision')
    rem=moves['L']['net_pp']+moves['T']['net_pp']
    assert F(decision['short_shift_pp'])==mass('S')-mass('L')
    assert F(decision['LT_pp'])==rem and int(decision['unchanged'])==ca['n00']+ca['n22']==1110
    sign=lambda x:(x>0)-(x<0)
    cd,cb=results['CD'],results['CB']
    cond=dict(LT_positive=rem>0,CD_positive=cd['delta']>0,CB_positive=cb['delta']>0,
              CD_contains_zero=cd['low']<=0<=cd['high'],
              matched_CD_same_sign=sign(matched['CD'][2])==sign(cd['delta']),
              matched_CB_same_sign=sign(matched['CB'][2])==sign(cb['delta']))
    assert all(int(decision[k])==v for k,v in cond.items())
    assert decision['previous_first']=='3' and decision['stop']=='31'
    print('PASS',len(files),'files. CD, CB',float(cd['delta']),float(cb['delta']),cond)
if __name__=='__main__':
    verify()
