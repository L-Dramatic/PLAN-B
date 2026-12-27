"""From a clean public copy, no third-party packages or private inputs needed."""
import csv,hashlib,json,math,subprocess,sys
from pathlib import Path

def verify():
    assert __debug__
    root=Path('reports/027')
    def data(file):
        return json.loads((root/file).read_bytes())
    def read(file):
        with (root/file).open(encoding='utf8',newline='') as f:
            return list(csv.DictReader(f))
    def close(x,y):
        assert abs(x-y)<=1e-8
    files=data('manifest.json')['files']
    for p,d in files.items():
        assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==d
    proto=data('protocol.json')
    assert all(files[p]==d for p,d in proto['frozen'].items())
    assert files['reports/027/inputs.json']==proto['inputs']
    shards=data('inputs.json')['files']
    assert len(shards)==234 and sum(z['observed'] for z in shards)==239592
    subprocess.run([sys.executable,'-B','tests/027/synthetic.py'],check=True)
    [raw]=read('summary.csv')
    [dec]=read('decision.csv')
    v={k:float(x) for k,x in raw.items() if x!='NA'}
    n=v['N']
    assert n==10378 and v['K']<=v['M']<=n and v['K']<=v['L0']<=v['TC']
    assert 0<=v['R0']<=v['L0'] and v['L0']-v['R0']==v['J0']
    s=v['sum_d']
    close(v['TC']-v['UC'],s)
    delta=s*100/n
    se=100*math.sqrt((v['sum_d2']-s*s/n)/(n*(n-1)))
    upper=100*v['sum_limit']/n
    lo=delta-1.96*se
    residual=100*v['J0']/n
    for k,y in dict(delta=delta,se=se,upper=upper,low=lo,high=delta+1.96*se,residual_pct=residual).items():
        close(v[k],y)
    assert upper>=delta-1e-8 and upper<=100*v['M']/n+1e-8
    z={(r['group'],r['arm'],r['metric']):float(r['value']) for r in read('diagnostics.csv') if r['value']!='NA'}
    close(z['paired','C','Y'],delta)
    close(z['paired','C','format_gain'],delta/2)
    for arm in ['TC','UC','TA','UA']:
        def value(k):
            return z['markers',arm,k]
        close(value('B')-value('V'),value('Y'))
        close(n-value('V'),n-value('O')+value('O')-value('B')+value('Y'))
        if arm in ('TC','UC'):
            close(v[arm],value('Y'))
    checks=data('checks.json')
    ok=checks['execution_ok']
    criteria=dict(execution_ok=int(ok),space=int(upper>=2),effect=int(delta>=2),lower_positive=int(lo>0),
                  match_positive=int(v['match']>0),boxed_positive=int(v['boxed']>0),remaining=int(residual>=1))
    first=next((i for i,yes in zip([1,2,2,3,3,3,4],criteria.values()) if not yes),5)
    assert dict(**criteria,first=first)=={k:int(x) for k,x in dec.items()}
    print('public PASS',len(files),'upper',upper,'delta',delta,'se',se,'CI',lo,delta+1.96*se,'first',first)

if __name__=='__main__':
    verify()
