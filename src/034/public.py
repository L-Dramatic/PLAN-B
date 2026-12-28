"""Aggregate verification, no dependency on a private clock, PyTorch or local caches."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
from itertools import product
from math import sqrt
from statistics import median
import hashlib,csv,sys,json,subprocess
from design import plan,name,jobs

root=Path('reports/034')
assert __debug__
def table(key):
    return list(csv.DictReader((root/(key+'.csv')).read_text(encoding='utf8').splitlines()))

def close(a,b):
    assert abs(float(a)-float(b))<=1e-8,(a,b)

for key,field in [('manifest','files'),('protocol','frozen')]:
    for path,h in json.loads((root/(key+'.json')).read_bytes())[field].items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
subprocess.run([sys.executable,'-B','tests/034/synthetic.py'],check=True)
alloc={(int(x['b']),int(x['half']),x['arm']):x for x in table('allocation')}
assert len(alloc)==64
for b in range(16):
    sample=plan(b)
    for h,k in product(range(2),'DU'):
        row=alloc[b,h,k]
        ids=sample[k+str(h)]
        assert int(row['rows'])==len(ids)==1024 and int(row['questions'])==len(set(i//2 for i in ids))
        assert int(row['x'])==int(row['y'])==int(row['shared'])==512 and int(row['coverage'])==2048
        c=int(row['tokens'])
        assert c+int(alloc[b,1-h,k]['tokens'])==789738 and c-int(row['other_half'])==int(row['half_gap'])
        assert int(row['DU_gap'])==int(alloc[b,h,'D']['tokens'])-int(alloc[b,h,'U']['tokens'])
fits=table('fit')
assert len(fits)==128
for row,job in zip(fits,jobs(),strict=True):
    assert row['model']==name(*job) and row['tokens']==alloc[job[:3]]['tokens']
    assert float(row['reg'])==.25 and max(float(row[k]) for k in ['gradient','independent_gradient'])<=1e-7
    close(row['objective'],row['independent_loss'])
assert len(table('gradient'))==128
for row in table('gradient'):
    d,u=map(float,[row['V_D'],row['V_U']])
    if u: close(row['ratio'],d/u)
    else: assert row['ratio']=='NA'
    assert sum(int(row[k]) for k in ('smaller','equal','larger'))==512
    assert abs(float(row['squared'])-float(row['check']))<=1e-9*(1+abs(float(row['check'])))
    assert float(row['complement_error'])<=1e-9
counts={x['model']:x for x in table('counts')}
edges={x['model']:x for x in table('guard')}
assert len(counts)==len(edges)==131
for h,vals in dict(A=(689,453,408),B=(857,598,566),T=(858,597,565)).items():
    assert tuple(int(counts[h][k]) for k in ['K_both','S_both','H'])==vals
    assert F(edges[h]['mean'])==dict(A=F(995461721,1773657600),B=F(21887896817,37246809600),T=F(388142387,665121600))[h]
for key,x in counts.items():
    assert int(x['n'])==1024 and int(edges[key]['n'])==160 and int(edges[key]['edges'])==1777
    acc=0
    for k in 'KS':
        assert sum(int(x[k+'_'+v]) for v in ['both','a','b','tie','reverse'])==1024
        for a in 'xy':
            acc+=2*int(x[k+a+'_ok'])+int(x[k+a+'_tie'])
    assert F(x['mean'])==F(acc,8192)
assert len(table('repeat'))==64
for v in table('repeat'):
    both,d,u,neither=[int(v[k]) for k in ['both','D_only','U_only','neither']]
    assert both+d+u+neither==1024
    for arm,n in [('D',d),('U',u)]:
        tag=name(int(v['b']),int(v['half']),arm,v['head'])
        assert int(counts[tag]['S_both'])==both+n
        assert all(v[arm+'_'+k]==val for k,val in counts[tag].items() if k!='n')
        assert v[arm+'_IF']==edges[tag]['mean']
def total(tag,key):
    if key=='IF':return F(edges[tag]['mean'])*160
    if key=='mean':return F(counts[tag]['mean'])*1024
    return F(counts[tag][key+'_both' if key in 'KS' else key])
diff={(x['head'],x['contrast'],x['metric'],int(x['b'])):x for x in table('differences')}
assert len(diff)==352
values={}
for row in table('moments'):
    h,c,k=[row[t] for t in ('head','contrast','metric')]
    n=160 if k=='IF' else 1024
    assert int(row['n'])==n and int(row['R'])==16
    def arm(a):
        return [sum(total('A' if a=='A' else name(b,i,a,h),k) for i in (0,1)) for b in range(16)]
    x,y=map(arm,c)
    assert F(row['left_total'])==sum(x) and F(row['right_total'])==sum(y)
    assert F(row['left_mean'])==sum(x)/(32*n) and F(row['right_mean'])==sum(y)/(32*n)
    r=[(a-b)/(2*n) for a,b in zip(x,y)]
    for i,v in enumerate(r):
        assert F(diff[h,c,k,i]['r'])==v
        close(diff[h,c,k,i]['pp'],100*v)
    assert F(row['R_sum'])==sum(r) and F(row['R_sq'])==sum(a*a for a in r)
    avg=sum(r)/16
    assert F(row['Q_sum'])==avg*n
    if k=='S':
        f={int(t['twice_R_q']):int(t['n']) for t in table('frequency') if t['head']==h}
        assert set(f)==set(range(-32,33)) and sum(f.values())==1024
        assert sum(i*m for i,m in f.items())==32*avg*n
        assert sum(i*i*m for i,m in f.items())==1024*F(row['Q_sq'])
    p=100*float(avg)
    close(p,row['delta'])
    for key,fn in [('minimum',min),('median',median),('maximum',max)]:
        close(row[key],100*fn(r))
    lo=[]
    for letter,m,z in [('Q',n,1.96),('R',16,2.132)]:
        se=100*sqrt((F(row[letter+'_sq'])-avg*avg*m)/(m-1)/m)
        assert int(row[letter+'_zero'])==int(se==0)
        for suffix,value in [('se',se),('lo',p-z*se),('hi',p+z*se)]:close(row[letter+'_'+suffix],value)
        lo.append(p-z*se)
    pos=sum(t>0 for t in r)
    assert int(row['positive'])==pos and int(row['zero'])==r.count(0) and int(row['negative'])==sum(t<0 for t in r)
    values[h,c,k]=p,min(lo),pos
assert len(values)==22
for h in 'PBTY':
    tag=['both','K','S','none']
    g={(x['before'],x['after']):int(x['n']) for x in table('old_flow') if x['head']==h}
    assert len(g)==16 and [sum(g[i,j] for j in tag) for i in tag]==[408,281,45,290]
    assert [sum(g[i,j] for i in tag) for j in tag]==dict(P=[561,288,32,143],B=[566,291,32,135],
        T=[565,293,32,134],Y=[566,304,24,130])[h]
    if h=='P':
        assert g['K','both']>=107 and g['both','K']>=42 and 288-g['K','K']>=138
j={x['P']+x['B']+x['T']:int(x['n']) for x in table('old_joint')}
assert len(j)==8 and [j['000']+j['111'],j['100']+j['011'],j['010']+j['101'],j['001']+j['110']]==[904,113,2,5]
d,l,pos=values['B','DU','S']
t=values['T','DU','S'][0]
a,m,g=(values['B','DU',k][0] for k in ['H','mean','IF'])
da=values['B','DA','IF'][0]
flags=[t<=0,a<0,m<0,g< -2,da< -2]
idx=next(i for i,bad in enumerate([d<=0,d<2 or l<=0 or pos<12,any(flags),True],2) if bad)
[record]=table('decision')
assert idx==int(record['trigger']) and int(record['positive'])==pos
for k,v in zip(['T_alarm','H_alarm','mean_alarm','DU_alarm','DA_alarm'],flags):assert int(record[k])==v
assert int(record['IF_risk'])==any(x[1]< -2 for key,x in values.items() if key[2]=='IF')
for k,v in dict(delta=d,T=t,H=a,mean=m,IF_DU=g,IF_DA=da).items():close(record[k],v)
print('PASS aggregates, 128 fits, 64 subsets, 22 contrasts, flow, B delta',d,'T delta',t,'first',idx)
