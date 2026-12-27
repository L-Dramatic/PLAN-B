"""Read-only verification from anonymous records. No private inputs or experiment imports."""
import csv,json,hashlib,math
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import numpy as np

ROOT=Path('reports/023')
students=['gemma-2-2b','lfm2.5-1.2b','qwen2.5-1.5b','smollm3-3b']
methods=['K2','D','Dm','U','P23','R','K4','K8','Full']

def read(k):
    with (ROOT/(k+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))

def close(x,y):
    assert abs(float(x)-float(y))<=1e-10

def subset(k,d):
    return [r for r in read(k) if r['domain']==d]

def allocation(d,alloc):
    flow,=subset('flow',d)
    n=len(alloc)
    ex=subset('exchange',d)
    eligible=sum(int(p['E']) for p in ex)
    m=sum(int(p['P23']) for p in ex)
    u=F(m,eligible) if eligible else F(0)
    assert [n,eligible,m,len(ex),n-2*len(ex)]==[int(flow[k]) for k in ['N','e','m','paired','single']]
    seen=set()
    for p in ex:
        ok=int(p['d2_ok'])*int(p['cost_ok'])
        assert ok==int(p['E'])==int(p['D']) and ok*int(p['d4_ok'])==int(p['P23'])
        assert int(p['Dm'])<=ok and F(p['U'])==u*ok
        for side in 'ab':
            q=p[side]
            assert q not in seen
            seen.add(q)
            a=alloc[q]
            assert a['role']==side and all(p[k]==a[k] for k in ['pair_id','E','P23','D','Dm','U'])
    freq={int(r['n']):int(r['questions']) for r in subset('frequency',d)}
    assert sum(freq.values())==n and sum(k*v for k,v in freq.items())==int(flow['positive'])
    assert sum(v for k,v in freq.items() if k>=4)==int(flow['eligible_n'])
    assert sum(int(x['Dm']) for x in ex)==m
    for q,r in alloc.items():
        assert (q in seen)==(r['pair_id']!='NA')
        if q not in seen:
            assert r['role']=='single' and all(not F(r[k]) for k in ['E','P23','D','Dm','U'])
        nr=0 if r['band']=='1' else 2
        assert int(r['R_k'])==0 and int(r['K2_k'])==nr
        for k in ['P23','D','Dm','U']:
            assert F(r[k+'_k'])==nr+F(r[k])*(2 if r['role']=='a' else -2)
        t=int(r['K8_k'])
        assert t==(0 if nr==0 else int(r['band']) if r['band'] in ['2','3'] else t)
        assert int(r['K4_k'])==min(t,4)
    cost={r['rule']:r for r in subset('costs',d)}
    for k in methods:
        r=cost[k]
        limit={'R':0,'K4':4,'K8':8,'Full':math.inf}.get(k,2)
        total=sum(min(i,limit)*v for i,v in freq.items() if i>1)
        assert total==F(r['rows']) and F(r['rows4'])==4*total and F(r['proxy4'])==4*F(r['proxy'])
        if k!='Full':
            assert sum(F(v[k+'_k']) for v in alloc.values())==total
        for col in ['rows','proxy']:
            assert F(r[col+'_delta'])==F(r[col])-F(cost['K2'][col])
            for ref in ['K2','Full']:
                assert F(r[col+'_'+ref])*F(cost[ref][col])==F(r[col])
        if k in ['P23','D','Dm','U']:
            assert int(r['violations'])==0 and F(r['added'])-F(r['saved'])==F(r['proxy_delta'])<=0
            assert sum(F(p[k]) for p in ex)==F(r['switches'])
            assert sum(F(p[k])*int(p['P23']) for p in ex)==F(r['overlap_P'])
    for col in ['added','saved','proxy_delta']:
        assert F(cost['U'][col])==u*F(cost['D'][col])
    return ex,m,u

def recover(r):
    # Rank class suffices for all allowed prefixes, even when fewer than k exist.
    rank={'1':1,'2':2,'3':3,'4':4,'5-8':8,'9+':9}[r['rank']]
    ans={}
    for k,t in [('R',1),('K2',2),('K4',4),('K8',8),('Full',9)]:
        hit=int(rank<=t)
        loss=0 if k=='Full' else float(r[k+'_J'])
        assert loss>=0 and (loss==0)==bool(hit)
        ans[k]=(hit,loss,int(loss<=.005))
    for k in ['P23','D','Dm']:
        ans[k]=ans[('K4' if r['role']=='a' else 'R') if int(r[k]) else 'K2']
    for k,v in ans.items():
        if k!='Full':
            assert all(int(r[k+'_'+s])==v[0] for s in ['H','strict','exact'])
            close(r[k+'_J'],v[1])
            assert int(r[k+'_near'])==v[2]
    weight=F(r['U'])
    ans['U']=tuple(a+weight*(b-a) for a,b in zip(ans['K2'],ans['D']))
    assert int(r['contribution'])==ans['P23'][0]-ans['K2'][0]
    assert int(r['vs_Dm'])==ans['P23'][0]-ans['Dm'][0]
    return ans

def audit_domain(d,alloc,ex,m,u,records):
    g=defaultdict(dict)
    for r in records:
        if r['domain']!=d:
            continue
        q=r['qid']
        assert all(r[k]==v for k,v in alloc[q].items())
        assert r['student'] not in g[q]
        g[q][r['student']]=r
    assert set(g)==set(alloc)
    n=len(g)
    data={q:[recover(g[q][s]) for s in students] for q in g}
    rows={(r['student'],r['rule']):r for r in subset('students',d)}
    totals=Counter()
    safe=nonworse=pos=0
    for j,s in enumerate(students):
        means={}
        for k in methods:
            out=rows[s,k]
            v=[z[j][k] for z in data.values()]
            h=sum(x[0] for x in v)
            totals[k]+=h
            assert all(F(out[f])==100*F(h,n) for f in ['hit','exact','strict'])
            if d=='V' and k=='R':
                assert h==[3180,4346,4812,4136][j]
                assert sum(z[j][k][0] for q,z in data.items() if alloc[q]['both']=='1')==[354,580,619,534][j]
            assert F(out['near'])==F(100*sum(x[2] for x in v),n)
            js=sorted(x[1] for x in v)
            means[k]=math.fsum(js)/n
            close(means[k],out['J'])
            changes=[z[j][k][0]-z[j]['K2'][0] for z in data.values()]
            assert sum(max(0,x) for x in changes)==F(out['fix']) and sum(max(0,-x) for x in changes)==F(out['harm'])
            assert F(out['delta'])==100*F(sum(changes),n)
            if k!='U':
                close(out['median'],sum(js[(n-1)//2:n//2+1])/(2-n%2))
                for p in [90,99]:
                    close(out['P'+str(p)],js[(n*p-1)//100])
        for k in methods:
            diff=means[k]-means['K2']
            close(rows[s,k]['J_delta'],diff)
            if means['K2']:
                close(rows[s,k]['relative'],diff/means['K2'])
        pos+=means['P23']>=0 and F(rows[s,'P23']['delta'])>0
        nonworse+=means['P23']<=means['K2']
        safe+=10*F(means['P23'])<=11*F(means['K2'])
    rates={k:F(25*v,n) for k,v in totals.items()}
    main,=subset('summary',d)
    assert all(F(main[k])==rates[k] for k in methods)
    for row in subset('curve',d):
        k=row['rule']
        vote=0
        for q,z in data.items():
            c=Counter(g[q][s]['winner_class'] for j,s in enumerate(students) if z[j][k][0])
            vote+=max(c.values(),default=0)
        assert vote==int(row['votes']) and F(row['shared'])==F(25*vote,n)
        assert F(row['gain_R'])==rates[k]-rates['R']
    best=max(rates[k] for k in methods[:4])
    assert main['F'].split('|')==[k for k in methods[:4] if rates[k]==best]
    assert all(F(main['vs_'+k])==rates['P23']-rates[k] for k in methods[:4])
    delta=rates['P23']-rates['K2']
    gamma=rates['P23']-best
    assert delta==F(main['delta']) and gamma==F(main['gamma'])
    pairs={r['pair_id']:r for r in subset('pairs',d)}
    changes=[]
    events=Counter()
    for p in ex:
        r=pairs[p['pair_id']]
        assert all(r[k]==v for k,v in p.items())
        ws=[]
        for j,s in enumerate(students):
            a,b=data[p['a']][j],data[p['b']][j]
            gain=a['K4'][0]-a['K2'][0]
            harm=b['K2'][0]-b['R'][0]
            assert gain==int(r['g'+str(j)]) and harm==int(r['l'+str(j)])
            assert gain-harm==int(r['w'+str(j)])
            close(r['aJ'+str(j)],a['K4'][1]-a['K2'][1])
            close(r['bJ'+str(j)],b['R'][1]-b['K2'][1])
            ws.append(gain-harm)
            if p['P23']=='1':
                events['fix']+=gain
                events['harm']+=harm
        assert sum(ws)==int(r['w'])==int(r['g'])-int(r['l'])
        if p['E']=='1':
            changes.append(ws)
    assert all(int(main[k])==events[k] for k in ['fix','harm'])
    tab={r['student']:r for r in subset('bounds',d)}
    for j,s in enumerate(students+['mean']):
        vals=[w[j] if j<4 else sum(w) for w in changes]
        unit=F(100,n*(4 if j==4 else 1))
        a=unit*sum(w for w in vals if w>0)
        b=unit*sum(sorted(vals)[len(vals)-m:])
        own=a if j<4 else unit*sum(v==1 for w in changes for v in w)
        assert a==F(tab[s]['any_gain']) and b==F(tab[s]['exact_gain']) and own==F(tab[s]['individual_gain'])
    assert a>=b>=delta and own>=a
    return dict(delta=delta,gamma=gamma,pos=pos,nonworse=nonworse,safe=int(safe==4),anycap=a,exact=b),data

def boot(alloc,ex,u,data):
    blocks=[[p['a'],p['b']] for p in sorted(ex,key=lambda x:x['pair_id'])]
    singles=[[q] for q in sorted(alloc) if alloc[q]['role']=='single']
    den=u.denominator
    def block(qs):
        return [int(den*sum(z[k][0]-z['K2'][0] for q in qs for z in data[q])) for k in ['P23','D','Dm','U']]
    matrices=[np.array(list(map(block,v)),dtype=np.int64) for v in (blocks,singles) if v]
    dist=read('bootstrap')
    assert len(dist)==10000
    gen=np.random.Generator(np.random.PCG64(23023))
    draws=[]
    for i,row in enumerate(dist):
        sums=np.zeros(4,dtype=np.int64)
        for matrix in matrices:
            count=len(matrix)
            weights=np.bincount(gen.integers(0,count,size=count,dtype=np.int64),minlength=count)
            sums+=weights@matrix
        delta=int(sums[0])
        gamma=delta-max(0,int(max(sums[1:])))
        out=tuple(F(25*v,den*len(data)) for v in [delta,gamma])
        assert int(row['draw'])==i+1 and out==(F(row['delta']),F(row['gamma']))
        draws.append(out)
    return [(sorted(v)[249],sorted(v)[9749]) for v in zip(*draws)]

def audit():
    if not __debug__:
        raise ValueError('assertions required')
    for name,x in json.loads((ROOT/'manifest.json').read_bytes()).items():
        b=(ROOT/name).read_bytes()
        assert hashlib.sha256(b).hexdigest()==x['sha256'] and len(b)==x['bytes'] and len(b.splitlines())==1+x['rows']
    alloc=read('allocation')
    assert len(alloc)==len({r['qid'] for r in alloc})==10897
    details={}
    for d in 'CV':
        z={r['qid']:r for r in alloc if r['domain']==d}
        details[d]=(z,*allocation(d,z))
    if 100*details['C'][2]<3670 or not details['V'][2]:
        print('A only: stage 2')
        return
    records=read('repeat')
    assert len(records)==43588
    c,data=audit_domain('C',*details['C'],records)
    v,_=audit_domain('V',*details['V'],records)
    (dl,dh),(gl,gh)=boot(details['C'][0],details['C'][1],details['C'][3],data)
    c.update(vd=v['delta'],vg=v['gamma'],dl=dl,gl=gl,delta_low=dl,delta_high=dh,gamma_low=gl,gamma_high=gh)
    decision,=read('decision')
    assert all(F(decision[k])==x for k,x in c.items())
    passes=[min(c['anycap'],c['exact'])>=1,
            c['delta']>=1 and dl>0 and c['pos']>=3 and c['vd']>0,
            c['nonworse']>=3 and c['safe']==1,
            2*c['gamma']>=1 and gl>0 and c['vg']>=0]
    stage=next((i for i,p in enumerate(passes,3) if not p),7)
    assert stage==int(decision['stage'])
    print('Independent public reconstruction OK',len(records),'rows, 10000 paired draws, stage',stage)

if __name__=='__main__':
    audit()
