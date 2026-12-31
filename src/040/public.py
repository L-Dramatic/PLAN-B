"""Standard library verification, from released aggregates only."""
from stats import *
def rows(name):
    return csvread(R/(name+'.csv'))
def group(name,f,m=None):
    return [r for r in rows(name) if r['fold']==str(f) and (not m or r['material']==m)]
def totals(name,keys,cols):
    def cnt(sub):
        c=Counter()
        for r in sub:
            for col in cols:
                c[tuple(r[k] for k in keys)+(col,)]+=int(r[col])
        return c
    assert cnt(group(name,'all'))==sum([cnt(group(name,f)) for f in range(4)],Counter())
def audit():
    result=[]
    work={}
    for f in [0,1,2,3,'all']:
        n=512 if f=='all' else 128
        for m in 'SK':
            metrics={k:[] for k in METRICS}
            marginal=Counter()
            for r in group('joint',f,m):
                z,e,w,u,v,x,y,h=[int(r[k]) for k in ('Z','Ze','W','U','V','xy','yx','n')]
                assert e in (0,z) and 0<=u<=(z==1)<=w==(x==y==1) and 0<=v<=(z==-1)
                assert z!=-1 or x==y==-1
                for k,val in zip(METRICS,(z,e,u,v,(z==1)-u,w,w-(z==1))):
                    metrics[k].extend([int(val)]*h)
                marginal['xy',x]+=h
                marginal['yx',y]+=h
            assert len(metrics['Z'])==n
            work[f,m]=metrics
            for k,a in metrics.items():
                result.append(dict(fold=f,material=m,metric=k,**estimate(a)))
            rep,=group('repeat',f,m)
            assert int(rep['n'])==n
            for k in METRICS[2:]:
                assert sum(metrics[k])==int(rep[k])
            for k in ('Z','Ze','xy','yx'):
                a=Counter(metrics[k]) if k in metrics else {i:marginal[k,i] for i in (-1,0,1)}
                assert [a[i] for i in (1,0,-1)]==[int(rep[k+'_'+s]) for s in ('pos','tie','neg')]
            for k in ('pos','neg'):
                assert int(rep['Z_'+k])-int(rep['Ze_'+k])==int(rep['drop_'+k])
            assert 0<=int(rep['robust'])<=int(rep['U'])
            signs=group('signs',f,m)
            assert len(signs)==81
            c={tuple(int(r['g'+str(j)]) for j in range(1,5)):int(r['n']) for r in signs}
            assert set(c)==set(GRID) and sum(c.values())==n
            for col,key in zip(('U','V','always_a','always_b'),[(1,-1,-1,1),(-1,1,1,-1),(1,)*4,(-1,)*4]):
                assert c[key]==int(rep[col])
            for j,t in enumerate((1,-1,-1,1)):
                for name,val in [('tie',0),('correct',t)]:
                    assert sum(a for g,a in c.items() if g[j]==val)==int(rep[name+str(j+1)])
            for k,i,j in [('xy',0,1),('yx',3,2)]:
                assert sum(a for g,a in c.items() if g[i]>0>g[j])==int(rep[k+'_both'])
                assert sum(a for g,a in c.items() if g[i]<0<g[j])==int(rep[k+'_reverse'])
            hist=group('history',f,m)
            diag,=[r for r in group('diagnostics',f,m) if r['group']=='total']
            assert sum(int(r['n']) for r in hist)==int(diag['n'])==n
            for field,k in [('both','old_both'),('U','U')]:
                assert sum(int(r['n'])*int(r[field]) for r in hist)==int(diag[k])
            for z,k in [(1,'pos'),(-1,'neg')]:
                assert sum(int(r['n']) for r in hist if int(r['Z'])==z)==int(diag[k])==metrics['Z'].count(z)
            assert all(int(diag[k])==sum(metrics[k]) for k in ('W','U','G'))
            assert sum(int(diag[k]) for k in ('old_pos','old_tie','old_neg'))==n
            if m=='S':
                for gs in [('pos','tie','neg'),('reverse','rest')]:
                    subset=[r for r in group('diagnostics',f,m) if r['group'] in gs]
                    for k in list(diag)[3:]:
                        assert sum(int(r[k]) for r in subset)==int(diag[k])
            comps,=group('components',f,m)
            assert sum(int(x) for x in list(comps.values())[2:])==n
            assert int(comps['t'])==metrics['Z'].count(1) and int(comps['nt'])==metrics['Z'].count(-1)
            for r in group('moments',f,m):
                assert F(r['mean'])*n==F(r['total']) and F(r['squares'])*n>=F(r['total'])**2
                if f=='all':
                    for k in ['total','squares','mean_absolute']:
                        by=[a for a in rows('moments') if a['material']==m and a['fold']!='all' and a['metric']==r['metric']]
                        assert sum(F(x[k]) for x in by)==F(r[k])*(4 if k=='mean_absolute' else 1)
        for k in PAIR:
            pairs=[r for r in group('paired',f) if r['metric']==k]
            for m in 'SK':
                assert Counter(int(r[m]) for r in pairs for _ in range(int(r['n'])))==Counter(work[f,m][k])
            d=[int(r['S'])-int(r['K']) for r in pairs for _ in range(int(r['n']))]
            result.append(dict(fold=f,material='S-K',metric=k,**estimate(d)))
    for actual,expected in zip(rows('summary'),result,strict=True):
        for k,val in expected.items():
            assert str(val)==actual[k] or (isinstance(val,float) and abs(float(actual[k])-val)<=1e-8)
    for name,keys in [('signs',4),('joint',7),('history',3),('paired',2)]:
        totals(name,list(rows(name)[0])[1:2+keys],['n'])
    totals('diagnostics',['material','group'],list(rows('diagnostics')[0])[3:])
    totals('components',['material'],list(rows('components')[0])[2:])
    assert len(rows('invariance'))==8 and len(rows('selection'))==4
    for r in rows('selection'):
        assert sum(map(int,list(r.values())[3:]))==256 and int(r['eligible'])>=int(r['selected'])==128
    for r in rows('invariance'):
        assert list(map(int,list(r.values())[2:9]))==[128,1024,256,256,256,256,512] and int(r['max_tokens'])<=1536
    ans=decision(result)
    assert {k:int(v) for k,v in rows('decision')[0].items()}==ans
    return ans['first']
if __name__=='__main__':
    sys.path.insert(0,'tests/040')
    from synthetic import tests
    tests()
    for name,k in [('manifest','files'),('protocol','frozen')]:
        for file,h in read(R/(name+'.json'))[k].items():
            assert sha(Path(file))==h,file
    first_hit=audit()
    assert not read(R/'checks.json')['blocked']
    print('PASS 040 public checks, first',first_hit)
