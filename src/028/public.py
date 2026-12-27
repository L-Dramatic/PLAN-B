"""Aggregate-only arithmetic and decision reconstruction. Run from the clean root."""
import csv,math,sys,hashlib,json,subprocess
from fractions import Fraction as F
from pathlib import Path

R=Path('reports/028')
def close(a,b):
    assert abs(float(a)-float(b))<=1e-8

def rebuild(z):
    r={k:F(v) for k,v in z.items() if k not in ('subset','left','right') and v!='NA'}
    n,g,s=r['N'],r['G'],r['sum_d']
    assert g>1 and r['left_total']-r['right_total']==s==r['gain']-r['loss']
    if 'flat' in r:
        assert r['up']+r['down']+r['flat']==n
    b=s/n
    se=100*math.sqrt(g/(g-1)*(r['D2']-2*b*r['nD']+b*b*r['n2']))/float(n)
    row=100*math.sqrt((r['sum_d2']-s**2/n)/(n*(n-1)))
    delta=100*b
    for k,v in dict(delta=delta,contribution=100*s/1763,U=100*r['gain']/n,H_minus=100*r['loss']/n,
                    se=se,row_se=row,low=float(delta)-1.96*se,high=float(delta)+1.96*se,
                    row_low=float(delta)-1.96*row,row_high=float(delta)+1.96*row).items():
        close(r[k],v)
    return r

def table(name):
    with (R/name).open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))

def verify():
    assert __debug__
    manifest=json.loads((R/'manifest.json').read_bytes())['files']
    for name,h in manifest.items():
        assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==h
    proto=json.loads((R/'protocol.json').read_bytes())
    assert all(manifest[f]==h for f,h in proto['frozen'].items())
    subprocess.run([sys.executable,'-B','tests/028/synthetic.py'],check=True)
    import align
    rows={(z['subset'],z['left'],z['right']):rebuild(z) for z in table('summary.csv')}
    assert len(rows)==54
    for key,r in rows.items():
        s,l,k=key
        if s=='all':
            for f in ['N','sum_d','sum_d2','gain','loss','left_total','right_total']:
                assert r[f]==sum(rows[part,l,k][f] for part in align.ANCHORS)
        else:
            assert r['N']==align.ANCHORS[s][0]
            if k in ['L','Q','W']:
                assert r['right_total']==align.ANCHORS[s][1+'LQW'.index(k)]
    r=rows['all','F','A']
    assert r['N']==1763
    controls={k:rows['all','F',k]['right_total'] for k in ('L','Q','W','raw','global','Borda')}
    best=max(controls.values())
    pos=sum(rows[s,'F','A']['sum_d']>0 for s in align.ANCHORS)
    low=float(r['delta'])-1.96*float(r['se'])
    vals=dict(execution_ok=int(json.loads((R/'checks.json').read_bytes())['execution_ok']),
              upper_pass=int(r['U']>=1),delta_pass=int(r['delta']>=1),lower_pass=int(low>0),
              positive=pos,direction_pass=int(pos>=3),lead=int(r['left_total']>best))
    first=next((j for j,k in [(1,'execution_ok'),(2,'upper_pass'),(3,'delta_pass'),(3,'lower_pass'),
                               (4,'direction_pass'),(4,'lead')] if not vals[k]),5)
    [decision]=table('decision.csv')
    assert all(int(decision[k])==x for k,x in dict(**vals,first=first).items())
    assert F(decision['best_total'])==best
    assert decision['best']=='|'.join(k for k,v in controls.items() if v==best)
    print('PASS 15 anchors, 54 paired summaries, delta U low high',*[float(r[k]) for k in ['delta','U','low','high']],
          'positive',pos,'best',decision['best'],'first',first)

if __name__=='__main__':
    verify()
