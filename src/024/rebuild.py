"""Public audit from locked actions and anonymous prefix comparisons only."""
import csv,hashlib,json,math
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict,Counter
import numpy as np

root=Path('reports/024')
names=['gemma-2-2b','lfm2.5-1.2b','qwen2.5-1.5b','smollm3-3b']
refs=['K3','T1ref','T2ref','Flip','Gap','Hash']
rules=refs+['P24','K2','K4','Full']
swaps=refs[1:]+['P24']
def read(k):
    with (root/(k+'.csv')).open(encoding='utf8') as f:
        yield from csv.DictReader(f)

def close(x,y):
    assert abs(float(x)-float(y))<=1e-10,(x,y)

def plans():
    p={}
    keys={}
    batches=defaultdict(set)
    assigned=set()
    links=set()
    costs={(r['domain'],r['batch_id'],r['student'],r['rule']):r for r in read('costs')}
    counts=Counter()
    for row in read('plans'):
        d,b,s,q=[row[k] for k in ('domain','batch_id','student','qid')]
        assert (s,q) not in p and keys.setdefault(q,(d,b,row['band']))==(d,b,row['band'])
        batches[d,b].add(q)
        assert int(row['K3'])=={'1':0,'2':2}.get(row['band'],3)
        assert int(row['K4'])=={'1':0,'2':2,'3':3}.get(row['band'],4)
        assert int(row['K2'])==(0 if row['band']=='1' else 2)
        assert row['f'] in (['NA'] if row['band']=='1' else ['0','1'])
        p[s,q]=row
    assert len(p)==43588 and len(keys)==10897
    for r in read('candidates'):
        s,k,a,b=r['student'],r['rule'],r['a'],r['b']
        assert keys[a][:2]==keys[b][:2]==(r['domain'],r['batch_id'])
        if r['gap_ok']=='0':
            assert r['cost_ok']=='NA' and r['status']=='gap_stop'
            continue
        assert r['status']==('cost' if r['cost_ok']=='0' else 'exchange') and a!=b
        for q in [a,b]:
            assert (s,k,q) not in links
            links.add((s,k,q))
            for f in ['pair_id','cost_ok','gap_ok']:
                assert p[s,q][k+'_'+f]==r[f]
            if r['cost_ok']=='1':
                assert int(p[s,q][k])==(4 if q==a else 2)
                assigned.add((s,k,q))
    for (d,b),qs in batches.items():
        for s in names:
            for k in rules:
                r=costs[d,b,s,k]
                assert int(r['N'])==len(qs) and int(r['violations'])==0
                if k=='Full':
                    continue
                dep=[int(p[s,q][k]) for q in qs]
                assert sum(dep)==int(r['rows']) and sum(min(x,2) for x in dep)==int(r['first_rows'])
                if k in swaps:
                    for q in qs:
                        assert ((s,k,q) in assigned)==(p[s,q][k]!=p[s,q]['K3'])
                        assert ((s,k,q) in links)==(p[s,q][k+'_pair_id']!='NA')
                    assert dep.count(4)==int(r['switches'])
                    if k=='P24':
                        counts[d]+=dep.count(4)
    for (d,b,s,k),r in costs.items():
        base=costs[d,b,s,'K3']
        if b=='all':
            vs=[costs[d,u,s,k] for domain,u in batches if domain==d]
            for f in ['N','switches','rows','first_rows','extra_rows','proxy','first_proxy','extra_proxy']:
                if all(v[f]!='NA' for v in vs):
                    assert sum(int(v[f]) for v in vs)==int(r[f])
            if k in ['K2','K3','K4']:
                assert int(r['rows'])=={'C':[7038,10423,13696],'V':[13840,20522,26972]}[d][int(k[-1])-2]
        for f in ['rows','proxy']:
            if r[f]=='NA':
                continue
            assert int(r[f])==int(r['first_'+f])+int(r['extra_'+f])
            assert int(r[f])-int(base[f])==int(r[f+'_delta'])
            if k in swaps:
                assert int(r[f])<=int(base[f]) and (f!='rows' or r[f]==base[f])
    assert len(batches)==171
    return p,counts

def unpack(pl):
    table=defaultdict(list)
    ids=set()
    for r in read('repeat'):
        q,s=r['qid'],r['student']
        assert (s,q) not in ids
        ids.add((s,q))
        row=pl[s,q]
        assert all(row[f]==r[f] for f in ['domain','batch_id','f','band'])
        rank=int(r['rank'][0])
        metrics={'Full':(1,0.,1)}
        for k in rules[:-1]:
            assert row[k]==r[k+'_k']
        for t in [2,3,4]:
            k='K'+str(t)
            h=int(rank<=t)
            loss=float(r[k+'_J'])
            near=int(loss<=.005)
            assert all(int(r[k+'_'+f])==h for f in ['H','strict','exact'])
            assert loss>=0 and (loss==0)==bool(h) and int(r[k+'_near'])==near
            metrics[k]=(h,loss,near)
        assert metrics['K2'][1]>=metrics['K3'][1]>=metrics['K4'][1]
        def bydepth(dep):
            return metrics['K'+str(max(2,int(dep)))]
        for k in swaps:
            metrics[k]=bydepth(row[k])
        off=[]
        for j,owner in enumerate(names):
            m=bydepth(pl[owner,q]['P24'])
            metrics['owner'+str(j)]=m
            if owner!=s:
                off.append(m)
        metrics['X']=tuple(math.fsum(v)/3 if i==1 else F(sum(v),3) for i,v in enumerate(zip(*off)))
        assert metrics['P24'][0]-metrics['K3'][0]==int(r['fix'])-int(r['harm'])
        metrics.update(rank=rank,s=s,q=q,f=r['f'],quart=r['quart'],band=r['band'])
        table[r['domain'],r['batch_id']].append(metrics)
    assert set(pl)==ids
    return table

def check_rates(r,values):
    n=len(values)
    assert int(r['N'])*4==n
    hits={k:F(100*sum(v[k][0] for v in values),n) for k in rules+['X']}
    assert all(F(r[k])==h for k,h in hits.items())
    best=max(hits[k] for k in refs)
    assert F(r['best'])==best and r['F'].split('|')==[k for k in refs if hits[k]==best]
    assert F(r['delta'])==hits['P24']-hits['K3']
    assert F(r['gamma'])==hits['P24']-best
    assert F(r['I'])==hits['P24']-hits['X']

def student(r,values):
    k=r['rule']
    sel=[v for v in values if v['s']==r['student']]
    n=len(sel)
    j=sorted(v[k][1] for v in sel)
    avg=math.fsum(j)/n
    base=math.fsum(v['K3'][1] for v in sel)/n
    close(avg,r['J'])
    close(avg-base,r['J_change'])
    if base:
        close((avg-base)/base,r['relative'])
    if k!='X':
        close(r['median'],(j[n//2]+j[(n-1)//2])/2)
        for col,p in [('P90',90),('P99',99),('maximum',100)]:
            close(r[col],j[math.ceil(p*n/100)-1])
    for f,i in [('hit',0),('strict',0),('exact',0),('near',2)]:
        assert F(r[f])==F(100*sum(v[k][i] for v in sel),n)
    assert int(r['safe'])==(F(avg)<=F(11,10)*F(base)) and int(r['nonworse'])==(avg<=base)
    diff=[v[k][0]-v['K3'][0] for v in sel]
    assert F(r['fix'])==sum(max(x,0) for x in diff) and F(r['harm'])==sum(max(-x,0) for x in diff)
    assert F(r['delta'])==F(100*sum(diff),n)

def resample(table):
    mat=[]
    js=[]
    for (d,b),records in sorted(table.items()):
        if d!='C':
            continue
        mat.append([len(records)//4]+[int(3*sum(v[k][0] for v in records)) for k in ['P24','X',*refs]])
        js.append([math.fsum(v[k][1] for v in records if v['s']==s) for s in names for k in ['K3','P24']])
    n=len(mat)
    assert n==58
    matrix=np.asarray(mat,dtype=np.int64)
    rng=np.random.Generator(np.random.PCG64(24024))
    values=defaultdict(list)
    for i,r in enumerate(read('bootstrap')):
        w=np.bincount(rng.integers(0,n,size=n,dtype=np.int64),minlength=n)
        count,own,other,*controls=map(int,w@matrix)
        assert int(r['draw'])==i+1 and int(r['N'])==count
        for k,num in [('delta',controls[0]),('gamma',max(controls)),('I',other)]:
            val=F((own-num)*25,3*count)
            assert val==F(r[k])
            values[k].append(val)
        nz=[(int(w[i]),v) for i,v in enumerate(js) if w[i]]
        for j in range(4):
            a,b=[math.fsum(c*v[u] for c,v in nz) for u in [2*j,2*j+1]]
            z=(b-a)/a
            close(z,r['J'+str(j)])
            values['J'+str(j)].append(z)
    ci={}
    for k,seq in values.items():
        assert len(seq)==10000
        seq.sort()
        ci[k+'_low'],ci[k+'_high']=seq[249],seq[9749]
    return ci

def audit():
    if not __debug__:
        raise RuntimeError('assertions must remain enabled')
    for file,record in json.loads((root/'manifest.json').read_bytes()).items():
        buf=(root/file).read_bytes()
        assert hashlib.sha256(buf).hexdigest()==record['sha256'] and len(buf)==record['bytes'] and len(buf.splitlines())==record['rows']+1
    pl,m=plans()
    if m['C']<147 or not m['V']:
        print('Insufficient planned switches',m)
        return
    table=unpack(pl)
    domains=defaultdict(list)
    for r in read('blocks'):
        v=table[r['domain'],r['batch_id']]
        check_rates(r,v)
        domains[r['domain']].extend(v)
    summary={r['domain']:r for r in read('summary')}
    for d,n,h in [('C',3670,12559),('V',7227,24748)]:
        assert len(domains[d])==4*n and sum(v['K3'][0] for v in domains[d])==h
        check_rates(summary[d],domains[d])
    control=defaultdict(list)
    for file in ('students','cross'):
        for r in read(file):
            student(r,domains[r['domain']])
            if r['rule']=='P24':
                control[r['domain']].append(r)
    for r in read('cross_blocks'):
        sel=[v for v in table[r['domain'],r['batch_id']] if v['s']==r['student']]
        key='owner'+str(names.index(r['owner']))
        assert int(r['hits'])==sum(v[key][0] for v in sel)
        assert int(r['own_minus_borrowed'])==sum(v['P24'][0]-v[key][0] for v in sel)
        close(r['loss_sum'],math.fsum(v[key][1] for v in sel))
        close(r['own_minus_J'],math.fsum(v['P24'][1]-v[key][1] for v in sel))
    index={(v['s'],v['q']):v for rows in domains.values() for v in rows}
    cash=defaultdict(list)
    for r in read('transfers'):
        a,b=[index[r['student'],r[x]] for x in ['a','b']]
        accepted=r['status']=='exchange'
        benefit=accepted*(a['K3'][1]-a['K4'][1])
        harm=accepted*(b['K2'][1]-b['K3'][1])
        assert (int(r['g']),int(r['l']))==(int(accepted and a['rank']==4),int(accepted and b['rank']==3))
        close(r['benefit'],benefit)
        close(r['harm'],harm)
        close(r['J_change'],harm-benefit)
        if accepted:
            cash[r['domain'],r['student'],r['rule']].append(r)
    for r in read('continuous'):
        arr=cash[r['domain'],r['student'],r['rule']]
        assert len(arr)==int(r['exchanges'])
        for col,flag in [('benefit','g'),('harm','l')]:
            close(r[col],math.fsum(float(v[col]) for v in arr))
            close(r['unchanged_'+col],math.fsum(float(v[col]) for v in arr if v[flag]=='0'))
        for col in ['harm','J_change']:
            tail=sorted((float(v[col]) for v in arr if float(v[col])>0),reverse=True)
            close(r['max_'+col],max(tail,default=0))
            close(r['top5_'+col],math.fsum(tail[:5]))
    ceiling=Counter()
    for r in read('bounds'):
        d,s,b=r['domain'],r['student'],r['batch_id']
        if b=='all':
            assert int(r['upper'])==ceiling[d,s]
            continue
        ranks=[v['rank'] for v in table[d,b] if v['s']==s and v['quart']!='NA']
        t=ranks.count(4)
        safe=len(ranks)-ranks.count(3)
        gain=min(t,safe//2)
        assert gain==int(r['upper']) and t==int(r['t']) and safe-t==int(r['s'])
        ceiling[d,s]+=gain
        ceiling[d,'mean']+=gain
    ci=resample(table)
    dec,=read('decision')
    for k,v in ci.items():
        if k.startswith('J'):
            close(v,dec[k])
        else:
            assert v==F(dec[k])
    C,V=summary['C'],summary['V']
    passes=[F(25*ceiling['C','mean'],3670)>=1,
        F(C['delta'])>=1 and ci['delta_low']>0 and sum(F(v['delta'])>0 for v in control['C'])>=3 and F(V['delta'])>0,
        sum(int(v['nonworse']) for v in control['C'])>=3 and all(int(v['safe']) for v in control['C']+control['V']),
        2*F(C['gamma'])>=1 and ci['gamma_low']>0 and F(V['gamma'])>=0,
        F(C['I'])>0 and ci['I_low']>0 and F(V['I'])>0]
    stage=next((i for i,v in enumerate(passes,2) if not v),7)
    assert int(dec['stage'])==stage
    print('Independent reconstruction OK',len(pl),'records',len(table),'blocks',m,'10000 draws. Stage',stage)

if __name__=='__main__':
    audit()
