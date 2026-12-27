"""Aggregate-only verifier. Does not touch private data or call prior code."""
from pathlib import Path
import csv,hashlib,json,math,subprocess,sys
from fractions import Fraction as F
from source import EXPECTED
ROOT=Path('reports/029')

def table(name):
    with (ROOT/name).open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))

def read(name):
    return json.loads((ROOT/name).read_bytes())

def rebuild(row):
    r={k:F(v) for k,v in row.items() if k not in ['subset','left','right'] and v!='NA'}
    n,g,s=r['N'],r['G'],r['sum_d']
    assert r['left_total']-r['right_total']==s==r['gain']-r['loss']
    assert n>=g>1
    if 'up' in r:
        assert r['up']+r['down']+r['flat']==n
    b=s/n
    delta=100*b
    assert delta==r['delta']==r['U']-r['H']
    assert r['U']==100*r['gain']/n and r['H']==100*r['loss']/n
    se=100*math.sqrt(g/(g-1)*(r['D2']-2*b*r['nD']+b*b*r['n2'])/n**2)
    rs=100*math.sqrt((r['sum_d2']-s*s/n)/(n*(n-1)))
    for prefix,sd in [('',se),('row_',rs)]:
        for k,v in [('se',sd),('low',float(delta)-1.96*sd),('high',float(delta)+1.96*sd)]:
            assert abs(float(r[prefix+k])-v)<=1e-8
    return r,float(delta)-1.96*se

def verify():
    assert __debug__
    manifest=read('manifest.json')['files']
    for path,h in manifest.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h
    assert all(manifest[k]==d for k,d in read('protocol.json')['frozen'].items())
    subprocess.run([sys.executable,'-B','tests/029/synthetic.py'],check=True)
    data={(r['subset'],r['left'],r['right']):rebuild(r) for r in table('summary.csv')}
    diag={r['subset']:r for r in table('diagnostics.csv')}
    assert len(data)==41 and len(diag)==6
    scores={}
    for (part,a,b),(r,_) in data.items():
        for name,val in [(a,r['left_total']),(b,r['right_total'])]:
            assert scores.setdefault((part,name),val)==val
        if part=='all' and ('Focus',a,b) in data:
            for k in ['N','left_total','right_total','gain','loss','sum_d','sum_d2','up','down','flat']:
                cells=[data[s,a,b][0] for s in EXPECTED]
                if all(k in v for v in cells):
                    assert r[k]==sum(v[k] for v in cells)
    for s,expected in EXPECTED.items():
        assert tuple(F(diag[s][k]) for k in ['N','L','Q','W','R'])==expected
        assert scores[s,'L']==expected[1] and scores[s,'R']==expected[4]
        assert data[s,'P','R'][0]['N']==expected[0]
    for k in 'LQWR':
        assert sum(F(diag[s][k]) for s in EXPECTED)==scores['all',k]==F(diag['all'][k])
    m,low=data['all','P','R']
    assert m['N']==1763 and m['G']==1762 and m['right_total']==1578
    rl=data['all','R','L'][0]
    assert rl['sum_d']==6 and rl['up']>=24 and rl['down']>=18
    d=diag['all']
    assert F(d['changed'])==m['up']+m['down']+F(d['changed_flat'])
    assert F(d['dominated'])==73 and F(d['restored'])-F(d['erased'])==F(d['net_recovery'])
    pos=sum(data[s,'P','R'][0]['sum_d']>0 for s in EXPECTED)
    totals={k:scores['all',k] for k in ('L','Q','W','LQ','LW','QW','B')}
    best=max(totals.values())
    ok=dict(execution_ok=int(read('checks.json')['execution_ok']),U_pass=int(m['U']>=1),
            delta_pass=int(m['delta']>=1),low_pass=int(low>0),positive=pos,direction_pass=int(pos>=3),
            lead=int(m['left_total']>best))
    tests=[(1,'execution_ok'),(2,'U_pass'),(3,'delta_pass'),(3,'low_pass'),(4,'direction_pass'),(4,'lead')]
    first=next((i for i,k in tests if not ok[k]),5)
    [decision]=table('decision.csv')
    assert all(int(decision[k])==v for k,v in dict(**ok,first=first).items())
    assert decision['best']=='|'.join(k for k,v in totals.items() if v==best)
    assert F(decision['best_total'])==best and F(decision['P_minus_028_best'])==m['sum_d']
    print('PASS 20 anchors, 41 paired rows, delta U low high',*[float(m[k]) for k in ('delta','U','low','high')],
          'positive',pos,'highest',decision['best'],'first',first)
if __name__=='__main__':
    verify()
