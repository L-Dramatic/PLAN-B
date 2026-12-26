"""Read-only public reconstruction, independent of selection and main metrics."""
from pathlib import Path
import json,csv,hashlib,math
from fractions import Fraction as F
from collections import defaultdict,Counter
import numpy as np

root=Path('reports/022')
fixed='RELSGNM'
rules='P'+fixed+'UQ'
students=['gemma-2-2b','lfm2.5-1.2b','qwen2.5-1.5b','smollm3-3b']

def table(k):
    with (root/(k+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))

def close(x,y):
    assert abs(float(x)-float(y))<=1e-10

def recover(lines):
    groups=defaultdict(dict)
    dist=Counter()
    late=Counter()
    for r in lines:
        q=r['qid']
        assert r['student'] not in groups[q]
        groups[q][r['student']]=r
        for k in rules:
            r[k]=F(r[k]) if k=='Q' else float(r[k]) if '/' not in r[k] else F(r[k])
            if isinstance(r[k],float):
                assert r[k] in [0,1]
                r[k]=int(r[k])
        r['both']=int(r['both'])
        for side in 'EL':
            for v in ['hit','exact','strict','near','loss']:
                col=side+v
                if r[col]!='NA':
                    r[col]=(float if v=='loss' else int)(r[col])
            if r[side+'loss']!='NA':
                assert r[side+'loss']>=0 and r[side+'exact']==int(r[side+'loss']==0)
                assert r[side+'near']==int(r[side+'loss']<=.005)
                assert r[side+'strict']<=min(r[side+'hit'],r[side+'exact'])
        if r['both']:
            close(r['diff'],r['Eloss']-r['Lloss'])
            dist[r['group']]+=1
            late[r['group']]+=r['P']
            assert r['E']==0 and r['L']==1 and r['U']==F(1,2)
        else:
            assert all(r[k]==int(r['Eloss']=='NA') for k in rules)
    out=[]
    for q,grp in sorted(groups.items()):
        a=[grp[s] for s in students]
        x=a[0]
        for k in [*rules,'bin','local','cell','group','same','both']:
            assert all(v[k]==x[k] for v in a)
        if x['both']:
            assert x['Q']==F(late[x['group']],dist[x['group']])
        out.append(a)
    return out

def value(r,k,f='hit'):
    if not r['both']:
        return r[('E' if r['Eloss']!='NA' else 'L')+f]
    p=r[k]
    return r['E'+f]*(1-p)+r['L'+f]*p

def total(a,k,field='hit'):
    return sum(value(v,k,field) for v in a)

def audit():
    if not __debug__:
        raise RuntimeError('retain assertions')
    for k,v in json.loads((root/'manifest.json').read_bytes()).items():
        b=(root/k).read_bytes()
        assert len(b)==v['bytes'] and hashlib.sha256(b).hexdigest()==v['sha256'] and len(b.splitlines())==v['rows']+1
    allq=recover(table('repeat'))
    both=[x for x in allq if x[0]['both']]
    n=len(both)
    flow={r['domain']+r['kind']:int(r['n']) for r in table('flow')}
    assert len(allq)==flow['Vsolved'] and n==flow['Vboth']>=256 and flow['Cboth']>=128
    sets={'dual':both,'plus':allq,'distinct':[x for x in both if x[0]['same']=='0']}
    for tag in ['11','12','21','22']:
        sets['omit_'+tag]=[a for a in both if a[0]['cell']!=tag]
    result={}
    for r in table('summary')+table('sensitivity'):
        tag=r['scope']
        name,field=tag,'hit'
        if tag.startswith(('dual_','plus_')):
            name,field=tag.split('_')
        data=sets[name]
        assert int(r['n'])==len(data)
        if not data:
            assert r['D']=='NA'
            continue
        z={k:F(25*sum(total(a,k,field) for a in data),len(data)) for k in rules}
        best=max(z[k] for k in fixed)
        assert r['F']==''.join(k for k in fixed if z[k]==best)
        z.update(D=z['P']-z['R'],best=best,DF=z['P']-best,DQ=z['P']-z['Q'],DM=z['P']-z['M'])
        assert all(F(r[k])==v for k,v in z.items())
        assert int(r['PMdifferent'])==sum(a[0]['P']!=a[0]['M'] and a[0]['same']=='0' for a in data)
        result[tag]=z
    d=result['dual']
    assert d['D']*n==result['plus']['D']*len(allq)
    caps={}
    for r in table('bounds'):
        a=sets[r['scope']]
        shared=sum(max(total(x,'E'),total(x,'L')) for x in a)
        independent=sum(max(value(v,'E'),value(v,'L')) for x in a for v in x)
        for k,v in [('shared',shared),('individual',independent)]:
            assert F(r[k])==F(25*v,len(a))
            assert F(r[k+'_gain'])==F(r[k])-result[r['scope']]['R']
        assert F(r['unreachable'])+F(r['individual'])==100
        assert all(result[r['scope']][k]<=F(r['shared']) for k in rules)
        caps[r['scope']]=F(r['shared_gain'])
    losses={}
    for r in table('students'):
        tag,j,k=r['scope'],students.index(r['student']),r['rule']
        xs=[a[j] for a in sets[tag]]
        length=len(xs)
        for field in ['hit','strict','near','exact']:
            assert F(r[field])==F(100*total(xs,k,field),length)
        cost=sorted(value(x,k,'loss') for x in xs)
        m=math.fsum(cost)/length
        close(m,r['J'])
        close((cost[length//2]+cost[(length-1)//2])/2,r['median'])
        for p in [90,99]:
            close(r['P'+str(p)],cost[math.ceil(p*length/100)-1])
        if tag=='dual':
            losses[j,k]=m
    for r in table('changes'):
        xs=sets[r['scope']]
        js=range(4) if r['student']=='mean' else [students.index(r['student'])]
        direction={'EL':1,'LE':-1,'stay':0,'all':None}[r['direction']]
        sel=[a for a in xs if direction is None or a[0]['P']-a[0]['R']==direction]
        count=Counter((value(a[j],'P'),value(a[j],'R')) for a in sel for j in js)
        assert len(sel)==int(r['questions'])
        assert [int(r[k]) for k in ['fix','harm','both','neither']]==[count[k] for k in [(1,0),(0,1),(1,1),(0,0)]]
        assert F(r['net_pp'])==F(100*(count[1,0]-count[0,1]),len(xs)*len(js))
    for r in table('diagnostics'):
        c=r['cell']
        xs=[a[students.index(r['student'])] for a in both if (c=='all' or a[0]['cell']==c) and a[0]['bin' if c=='all' else 'local']==r['bin']]
        num=len(xs)
        assert num==int(r['n'])
        if num:
            vals=sorted(float(x['diff']) for x in xs)
            close(r['median'],(vals[num//2]+vals[(num-1)//2])/2)
            assert F(r['late'])==F(50*sum(int(x>=-.005)+int(x>.005) for x in vals),num)
            for k in 'PR':
                assert F(r['hit'+k])==F(100*total(xs,k),num)
                close(r['J'+k],math.fsum(value(x,k,'loss') for x in xs)/num)
    # Independent multinomial-count weighting using the same stream of whole-question draws.
    arr=np.array([[total(a,k) for k in 'PRELSGNM'] for a in both],dtype=np.int64)
    rng=np.random.Generator(np.random.PCG64(22022))
    samples=[]
    for i,row in enumerate(table('bootstrap')):
        w=np.bincount(rng.integers(0,n,size=n,dtype=np.int64),minlength=n)
        x=w@arr
        v=(int(x[0]-x[1]),int(x[0]-max(x[1:])),int(x[0]-x[-1]))
        assert int(row['draw'])==i+1 and v==tuple(int(row[k]) for k in ['PR','PF','PM'])
        samples.append(v)
    assert len(samples)==10000
    dec,=table('decision')
    for k,seq in zip(['PR','PF','PM'],zip(*samples)):
        t=sorted(seq)
        assert (F(dec[k+'low']),F(dec[k+'high']))==(F(25*t[249],n),F(25*t[9749],n))
    pos=sum(sum(value(a[j],'P')-value(a[j],'R') for a in both)>0 for j in range(4))
    safe=sum(losses[j,'P']<=losses[j,'R'] for j in range(4))
    guard=all(F(losses[j,'P'])<=F(11,10)*F(losses[j,'R']) for j in range(4))
    stable=all(tag in result and result[tag]['D']>0 for tag in sets if tag.startswith('omit_'))
    if caps['plus']<F(3,10):
        stage=3
    elif pos<3 or d['D']<3 or F(dec['PRlow'])<=0 or result['plus']['D']<F(3,10):
        stage=4
    elif safe<3 or not guard or not stable:
        stage=5
    elif d['DF']<2 or d['DQ']<=0:
        stage=6
    else:
        stage=7
    assert stage==int(dec['stage']) and safe==int(dec['nonworse']) and pos==int(dec['positive'])
    print('Independent reconstruction',n,len(allq),stage,flush=True)
if __name__=='__main__':
    audit()
