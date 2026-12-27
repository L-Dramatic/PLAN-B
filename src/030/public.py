"""Rebuild from public question aggregates only. No checkpoint, network or labels."""
from pathlib import Path
from fractions import Fraction as F
import math,json,csv,subprocess,hashlib,sys

R=Path('reports/030')
def table(name):
    with (R/name).open(encoding='utf8',newline='') as src:
        return list(csv.DictReader(src))

def verify():
    assert __debug__
    load=lambda name:json.loads((R/name).read_bytes())
    manifest=load('manifest.json')['files']
    for p,h in manifest.items():
        assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
    assert all(manifest[p]==h for p,h in load('protocol.json')['frozen'].items())
    subprocess.run([sys.executable,'-B','tests/030/synthetic.py'],check=True)
    diag={(v['group'],v['arm'],v['metric']):v['value'] for v in table('diagnostics.csv')}
    means={k:F(diag['arm',k,'mean']) for k in ['A','G','V','E','M','C','Cp']}
    rows={}
    for row in table('summary.csv'):
        l,r=row['left'],row['right']
        v={k:F(t) for k,t in row.items() if k not in ['left','right'] and t!='NA'}
        n,s,t=v['N'],v['sum_d'],v['sum_d2']
        assert 120<=n<=160 and v['left_sum']==n*means[l] and v['right_sum']==n*means[r]
        assert s==v['left_sum']-v['right_sum']==v['gain']-v['loss']
        assert v['up']+v['down']+v['flat']==n
        se=100*math.sqrt((t-s*s/n)/(n*(n-1)))
        d=100*s/n
        assert d==v['delta']==v['U']-v['H'] and v['U']==100*v['gain']/n and v['H']==100*v['loss']/n
        for k,target in dict(se=se,low=float(d)-1.96*se,high=float(d)+1.96*se).items():
            assert abs(float(v[k])-target)<=1e-8
        rows[l,r]=(v,float(d)-1.96*se)
    assert len(rows)==5
    v,lo=rows['C','A']
    best=max(means[k] for k in 'GEM')
    positive=means['Cp']>means['A']
    cond=dict(execution_ok=int(load('checks.json')['execution_ok']),U_pass=int(v['U']>=2),
              delta_pass=int(v['delta']>=2),low_pass=int(lo>0),lead=int(means['C']>best),wording_pass=int(positive))
    tests=[(1,'execution_ok'),(2,'U_pass'),(3,'delta_pass'),(3,'low_pass'),(4,'lead'),(4,'wording_pass')]
    first=next((i for i,k in tests if not cond[k]),5)
    [decision]=table('decision.csv')
    assert all(int(decision[k])==x for k,x in dict(**cond,first=first).items())
    assert decision['best']=='|'.join(k for k in 'GEM' if means[k]==best)
    assert F(decision['best_sum'])==best*v['N'] and F(decision['Cp_delta'])==100*(means['Cp']-means['A'])
    for metric in ['tokens','calls']:
        cost=lambda arm:int(diag['cost',arm,metric])
        assert cost('C')==cost('A')+cost('G') and cost('M')==cost('A')+cost('E')
    print('PASS',len(manifest),'files, 5 pairs. delta U H low high',*[float(v[k]) for k in ['delta','U','H','low','high']],
          'best',decision['best'],'first',first)
if __name__=='__main__':
    verify()
