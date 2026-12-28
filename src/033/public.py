"""Standard library only. Run from a clean export in the repository layout."""
import json,hashlib,csv,subprocess,sys
from pathlib import Path
from fractions import Fraction as F
from math import sqrt
from collections import Counter
assert __debug__
base=Path('reports/033')
for file,key in [('manifest.json','files'),('protocol.json','frozen')]:
    entries=json.loads((base/file).read_bytes())[key]
    for path,digest in entries.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
subprocess.run([sys.executable,'-B','tests/033/synthetic.py'],check=True)

def table(k):
    with (base/(k+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))

def close(actual,expected):
    assert abs(float(actual)-expected)<=1e-8,(actual,expected)

def interval(x,mult):
    n=int(x['n'])
    delta=F(x['left_sum'])-F(x['right_sum'])
    assert delta==F(x['sum_diff']) and n==sum(int(x[k]) for k in ['up','down','same'])
    ss=F(x['sum_sq'])
    assert int(x['identical'])==(ss==0)
    p=float(delta*100/n)
    se=100*sqrt((ss-delta**2/n)/(n*(n-1)))
    low,high=p-mult*se,p+mult*se
    for key,val in zip(['delta','se','lower','upper'],[p,se,low,high]):
        close(x[key],val)
    return p,low,high

fits=table('fit')
sel=table('selection')
assert len(fits)==30 and len(sel)==24
names='APBTYZL'
chosen={}
for h in names[1:]:
    rows=[r for r in sel if r['head']==h]
    assert sorted(float(v['reg']) for v in rows)==[1/64,.25,4,64]
    best=max(rows,key=lambda x:(int(x['double']),int(x['credit2']),float(x['reg'])))
    assert [v for v in rows if int(v['chosen'])]==[best]
    chosen[h]=float(best['reg'])
    assert sorted(float(v['reg']) for v in fits if v['head']==h and v['stage']=='final')==[chosen[h]]
    assert sorted(float(v['reg']) for v in fits if v['head']==h and v['stage']=='selection')==[1/64,.25,4,64]
for x in fits:
    assert max(float(x['gradient']),float(x['check_gradient']))<=1e-7
    close(x['objective'],float(x['check_objective']))
summary={r['head']:r for r in table('summary')}
assert set(names)==summary.keys()
def total(k,h):
    r=summary[h]
    if k=='mean':
        return F(sum(2*int(r[d+'_ok'])+int(r[d+'_tie']) for d in ['Kx','Ky','Sx','Sy']),8)
    return int(r[k+'_both' if k in 'KS' else k])
for h,r in summary.items():
    assert int(r['n'])==1024
    close(r['mean'],total('mean',h)/1024)
    t={(x['before'],x['after']):int(x['n']) for x in table('transitions') if x['head']==h}
    assert len(t)==16 and sum(t.values())==1024
    for s in 'HWXF':
        assert sum(t[s,q] for q in 'HWXF')==int(summary['A'][s])
        assert sum(t[q,s] for q in 'HWXF')==int(r[s])
    assert total('H',h)-total('H','A')==sum(t[q,'H']-t['H',q] for q in 'WXF')
pairs={}
for x in table('paired'):
    c=x['control']
    assert int(x['n'])==1024
    assert int(x['both'])+int(x['up'])==int(x['left_sum'])==total('S','P')
    assert int(x['both'])+int(x['down'])==int(x['right_sum'])==total('S',c)
    assert int(x['neither'])+int(x['both'])==int(x['same'])
    assert int(x['sum_sq'])==int(x['up'])+int(x['down'])
    pairs[c]=interval(x,2.64)
assert ''.join(pairs)=='ABTYZL'
d,lo,hi=map(min,zip(*pairs.values()))
best=''.join(c for c,v in pairs.items() if v[0]==d)
diff={}
for x in table('warnings'):
    k=x['metric']
    assert int(x['n'])==1024 and F(x['left_sum'])==total(k,'P') and F(x['right_sum'])==total(k,'A')
    diff[k]=interval(x,1.96)[0]
assert diff['S']==pairs['A'][0]
guard={}
for x in table('guard'):
    assert int(x['n'])==160 and int(x['edges'])==1777
    assert F(x['mean'])==F(x['left_sum'])/160 and F(x['right_sum'])/160==F(995461721,1773657600)
    guard[x['head']]=interval(x,1.96)
assert set(guard)==set(names)
g=guard['P'][0]
alarm=[diff['H']<=0,diff['mean']<0,diff['K']< -2,g< -2]
trigger=next(i for i,v in enumerate([d<=0,d<2 or lo<=0 or diff['S']<5,any(alarm),True],2) if v)
[x]=table('decision')
assert int(x['trigger'])==trigger and best==x['strongest']
for k,v in dict(D=d,lower=lo,upper=hi,H=diff['H'],K=diff['K'],mean=diff['mean'],IF=g,gain=diff['S']).items():
    close(x[k],v)
assert [int(x[k+'_alarm']) for k in ['H','mean','K','IF']]==alarm and int(x['IF_risk'])==(guard['P'][1]< -2)
print('aggregate PASS',chosen,best,d,lo,hi,'IF',guard['P'],'first',trigger)
