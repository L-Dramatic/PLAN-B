"""Standard-library reconstruction from an export, including gates and warning flags."""
import sys,hashlib,json,csv,subprocess
from collections import Counter
from itertools import product
from math import sqrt
from fractions import Fraction as F
from pathlib import Path
import audit

base=Path('reports/035')
assert __debug__
def read(name):
    return list(csv.DictReader((base/(name+'.csv')).read_text(encoding='utf8').splitlines()))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def verify_row(row):
    n=int(row['n'])
    s,q=F(row['total']),F(row['squares'])
    se=100*sqrt((q-s*s/n)/n/(n-1))
    p=float(s*100/n)
    data=dict(pp=p,se=se,lo=p-1.96*se,hi=p+1.96*se,zero=int(not se))
    audit.compare(row,data)
    if 'left' in row:
        assert F(row['left'])-F(row['right'])==s
        for k in ['left','right']:
            assert F(row[k])/n==F(row[k+'_mean'])
        assert sum(int(row[k]) for k in ('up','down','same'))==n
    return data

def main():
    for file,key in [('manifest','files'),('protocol','frozen')]:
        obj=json.loads((base/(file+'.json')).read_bytes())
        for name,h in obj[key].items():
            assert sha(name)==h,name
    checks=json.loads((base/'checks.json').read_bytes())
    assert checks['protocol']==sha(base/'protocol.json')
    subprocess.run([sys.executable,'-B','tests/035/synthetic.py'],check=True)
    folds=read('folds')
    assert len(folds)==8
    for r in folds:
        assert [int(r[k]) for k in ['train','rows','x','y','candidates','eval','eval_arm_candidates','key_overlap','pair_overlap']]==[768,1536,768,768,3072,256,1024,0,0]
    for k in 'KS':
        assert sum(int(r['train_tokens'])-3*int(r['eval_tokens']) for r in folds if r['arm']==k)==0
    scales=['shared','native']
    models=read('fit')
    assert len(models)==16
    for row,(f,s,k) in zip(models,product(range(4),scales,'KS'),strict=True):
        assert row['model']==f'{f}_{s}_{k}' and int(row['rows'])==1536
        assert float(row['reg'])==.25 and max(float(row[key]) for key in ['gradient','check_grad'])<=1e-7
        assert abs(float(row['objective'])-float(row['check_loss']))<=1e-8 and float(row['grad_gap'])<=1e-8
    for i in range(0,16,4):
        assert all(models[i][k]==models[i+1][k] for k in ['r','k'])
    assert sum(int(r['n']) for r in read('blind'))==60697
    assert [sum(int(r['n']) for r in read('gaps') if r['feed']==feed) for feed in ['new','guard']]==[20480,30209]
    counts={(r['scale'],r['arm'],r['fold']):r for r in read('counts')}
    assert len(counts)==25
    for key,row in counts.items():
        n=int(row['n'])
        credit=0
        for c in 'KS':
            assert sum(int(row[c+'_'+x]) for x in ['both','reverse','a','b','tie'])==n
            for d in 'xy':
                assert sum(int(row[c+d+'_'+x]) for x in ['correct','wrong','tie'])==n
                credit+=int(row[c+d+'_correct'])*2+int(row[c+d+'_tie'])
        assert F(row['mean'])==F(credit,8*n)
    A=counts['original','A','all']
    assert [int(A[k]) for k in ['K_both','S_both','H','Kx_correct','Ky_correct','Sx_correct','Sy_correct']]==[689,453,408,924,789,839,637]
    guards=read('guard')
    ifmean={'A':F(995461721,1773657600)}
    assert len(guards)==21 and F(guards[0]['mean'])==ifmean['A']
    assert all(int(r['edges'])==1777 and int(r['n'])==160 for r in guards)
    for s,k in product(scales,'KS'):
        a=[r for r in guards if r['scale']==s and r['arm']==k]
        assert len(a)==5 and a[-1]['fold']=='mean'
        ifmean[s,k]=sum(F(r['mean']) for r in a[:4])/4
        assert ifmean[s,k]==F(a[-1]['mean'])
    freq=read('frequency')
    summary={(x['scale'],x['fold']):x for x in read('repeat')+read('summary')}
    moments={(x['scale'],x['fold'],x['metric']):x for x in read('moments')}
    pairs={(x['scale'],x['fold'],x['pair'],x['metric']):x for x in read('paired')}
    assert (len(freq),len(summary),len(moments),len(pairs))==(128,10,50,126)
    values={key:verify_row(row) for key,row in pairs.items()}
    for (s,f,c,metric),row in pairs.items():
        for arm,side in zip(c,['left','right']):
            if metric=='IF':
                assert f=='all' and F(row[side+'_mean'])==ifmean['A' if arm=='A' else (s,arm)]
            else:
                r=counts['original' if arm=='A' else s,arm,f]
                expected=F(r['mean'])*int(r['n']) if metric=='mean' else int(r[metric+'_both' if metric in 'KS' else metric])
                assert F(row[side])==expected
    computed={}
    for s in scales:
        total=Counter()
        for f in ['0','1','2','3','all']:
            if f!='all':
                bins={tuple(int(x[k]) for k in ['KK','KS','SK','SS']):int(x['n']) for x in freq if x['scale']==s and x['fold']==f}
                assert set(bins)==set(product([0,1],repeat=4)) and min(bins.values())>=0 and sum(bins.values())==256
                total.update(bins)
            else:
                bins=total
            rec,stats,joint,hm=audit.reconstruct(bins)
            computed[s,f]=rec
            audit.compare(summary[s,f],rec)
            for k,v in stats.items():
                audit.compare(moments[s,f,k],v)
            for k in 'KS':
                r=counts[s,k,f]
                assert [int(r[v+'_both']) for v in 'KS']==[rec[k+v] for v in 'KS']
                q=0 if k=='K' else 2
                assert int(r['H'])==sum(v*x[q]*x[q+1] for x,v in bins.items())
            audit.compare(pairs[s,f,'SK','S'],stats['delta'])
            audit.compare(pairs[s,f,'SK','H'],hm)
            krow=pairs[s,f,'SK','K']
            assert F(krow['total'])==-stats['C']['total'] and F(krow['squares'])==stats['C']['squares']
            if f=='all':
                tab=[x for x in read('cross') if x['scale']==s]
                assert len(tab)==9 and all(joint[int(x['row']),int(x['column'])]==int(x['n']) for x in tab)
    cross=[x for x in read('cross') if x['scale']=='both']
    assert len(cross)==9
    for s,axis in zip(scales,['row','column']):
        u=computed[s,'all']
        assert [sum(int(x['n']) for x in cross if int(x[axis])==k) for k in [1,-1,0]]==[u['only_S'],u['only_K'],u['both']+u['neither']]
    for s,k in product(scales,'KS'):
        a=[x for x in read('transitions') if x['scale']==s and x['kind']==k]
        assert len(a)==16
        for axis,r in [('row',A),('column',counts[s,k,'all'])]:
            h,j,l=[int(r[t]) for t in ['H','K_both','S_both']]
            assert [sum(int(x['n']) for x in a if x[axis]==v) for v in ['both','K','S','none']]==[h,j-h,l-h,1024-j-l+h]
    for k in ['S','H']:
        diag=[r for r in read('diagnostics') if r['metric']==k]
        for row in diag:
            verify_row(row)
        for field in ['n','left','right','up','down','total','squares']:
            assert sum(F(x[field]) for x in diag)==F(pairs['shared','all','SK',k][field])
    main=computed['shared','all']
    n=sum(computed['shared',str(i)]['delta']>0 for i in range(4))
    native=computed['native','all']['delta']
    [d]=read('decision')
    for s in scales:
        harms=[]
        for a,c,k in [('K','SK','K'),('H','SK','H'),('IF','SK','IF'),('IF_A','SA','IF')]:
            x=values[s,'all',c,k]
            assert int(d[s+'_'+a+'_alarm'])==(x['pp']< -2)
            assert int(d[s+'_'+a+'_risk'])==(x['lo']< -2)
            harms.append(x)
        assert int(d[s+'_risk'])==any(x['lo']< -2 for x in harms)
        if s=='shared':
            trigger=audit.decision(main['delta'],main['lo'],n,native,[x['pp'] for x in harms])
            audit.compare(d,dict(trigger=trigger,wins=n,native=native,H=harms[1]['pp'],IF=harms[2]['pp'],IF_A=harms[3]['pp'],
                delta_nonpositive=int(main['delta']<=0),below_three=int(main['delta']<3),interval=int(main['lo']<=0),
                too_few=int(n<3),native_nonpositive=int(native<=0),gap_nonpositive=int(main['G']<=0),
                **{k:main[k] for k in ['delta','C','lo','hi']}))
    print('PASS aggregate reconstruction',main,'positive',n,'native',native,'trigger',trigger)

if __name__=='__main__':
    main()
