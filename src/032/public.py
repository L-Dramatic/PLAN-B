"""Offline public arithmetic and synthetic checks, standard library only."""
from pathlib import Path
from fractions import Fraction as F
import csv,json,sys,math,subprocess,hashlib

R=Path('reports/032')
def load(name):
    return json.loads((R/name).read_bytes())

def table(name):
    with (R/(name+'.csv')).open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))

def verify():
    assert __debug__
    manifest=load('manifest.json')['files']
    for p,h in manifest.items():
        assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
    cfg=load('protocol.json')
    assert cfg['frozen'].items()<=manifest.items()
    checks=load('checks.json')
    assert checks['protocol_sha256']==manifest['reports/032/protocol.json']
    subprocess.run([sys.executable,'-B','tests/032/synthetic.py'],check=True)
    if not checks['execution_ok']:
        assert table('decision')[0]['first']=='1'
        print('BLOCKED',checks['reason'])
        return
    a,b=table('states')
    assert a['condition']=='R' and b['condition']=='P'
    code='HWXF'
    trans={r['R']:r for r in table('transition')}
    for idx,row in enumerate((a,b)):
        assert sum(int(row[s]) for s in code)==int(row['N'])==1024
        assert int(row['J'])==int(row['W'])+int(row['H'])
        robust=int(row['robust_W'])
        assert 0<=robust<=int(row['W']) and F(row['robust_all'])==F(robust,1024)
        assert (str(F(robust,int(row['W']))) if int(row['W']) else 'NA')==row['within_W']
        for s in code:
            assert sum(int(trans[t][s] if idx else trans[s][t]) for t in code)==int(row[s])
    vals={}
    for r in table('summary'):
        k=r['metric']
        hist=[int(r[z]) for z in ('m2','m1','z','p1','p2')]
        assert min(hist)>=0 and sum(hist)==int(r['groups'])==512
        s=sum(F(i*h,2) for i,h in enumerate(hist,-2))
        ss=sum(F(i*i*h,4) for i,h in enumerate(hist,-2))
        assert F(r['sum_v'])==s and F(r['sum_v2'])==ss
        d=100*s/512
        assert F(r['delta'])==d==F(100*(int(a[k])-int(b[k])),1024)
        se=100*math.sqrt((ss-s*s/512)/(512*511))
        lo,hi=float(d)-1.96*se,float(d)+1.96*se
        for t,x in zip(('se','low','high'),(se,lo,hi)):
            assert abs(float(r[t])-x)<=1e-8
        vals[k]=(d,lo,hi)
    assert set(vals)==set('HWXFJ') and vals['W'][0]==vals['J'][0]-vals['H'][0]
    rd=100*(F(a['robust_all'])-F(b['robust_all']))
    d,lo,hi=vals['W']
    flags=dict(W10=d>=10,low_positive=lo>0,J_positive=vals['J'][0]>0,robust_positive=rd>0)
    first=2 if d<10 or lo<=0 else 3 if vals['J'][0]<=0 or rd<=0 else 4
    [v]=table('decision')
    assert int(v['execution_ok'])==1 and int(v['first'])==first and F(v['robust_delta'])==rd
    assert all(int(v[k])==int(x) for k,x in flags.items())
    direct=table('direction')
    for row in direct:
        assert int(row['N'])==sum(int(row[k]) for k in ('strict','reverse','both_a','both_b','either_tie'))==1024
        assert F(row['equal'])==(F(row['x'])+F(row['y']))/2
    assert sum(int(r['reverse']) for r in direct)==int(v['reverse_both'])+int(v['reverse_any'])
    for row in table('lengths'):
        n=int(row['N'])
        if row['delta']!='NA':
            assert all(sum(int(row[k+s]) for s in code)==n for k in 'RP')
            assert F(row['delta'])==F(100*(int(row['RW'])-int(row['PW'])),n)
    print('PASS',len(manifest),'files, W delta, interval',float(d),lo,hi,'first',first)
if __name__=='__main__':
    verify()
