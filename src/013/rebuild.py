"""Read-only standard-library verifier. Requires only public 012/013 derived CSVs."""
from fractions import Fraction as F
from pathlib import Path
from collections import defaultdict
from statistics import median
from itertools import product
import csv,io,re
from hull import optimum
from planes import points

NA = 'NA'
ORDER = ('G','F','Q1','Q')
BASIC = ['G','F','Q','Q1','D_F','D_Q1','D_Q']
PHYSICAL = BASIC+['R','D_R','P4_F','P4_Q1','P4_Q']
ROUTES = {}
for a,b,c in product(ORDER,repeat=3):
    ROUTES[f'M_{a}_{b}_{c}'] = ['G']+[('P4_'+v if v!='G' else 'G') for v in (a,b,c)]
LIB = BASIC+list(ROUTES)
HARD = ['G','F','D_F']+[k for k,v in ROUTES.items() if set(v)<={'G','P4_F'}]
LEVELS = {'B0':3,'B1':4,'B2':7,'B3':71}
FIELDS = ['X','Z','tau1','tau2','tau3','tau4','over','pauses','resumes']
CELLS = ('H4','A4','H1','A1')


def ratio(a,b):
    return F(a,b) if b else NA


def read_csv(p):
    with p.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def load(root,c):
    rows = []
    qs = None
    for b in range(4):
        name = f'{c}-b{b}.csv'
        new = read_csv(root/'repeat'/name)
        old = read_csv(Path('reports/012/repeat')/name)
        if qs is None:
            qs = sorted({r['qid'] for r in old})
        assert len(qs)==30 and all(re.fullmatch('[a-f0-9]{16}',q) for q in qs)
        expected = [(c,q,str(j),s) for q in qs for j in range(b*25,b*25+25) for s in 'AB']
        for x,y,key in zip(new,old,expected,strict=True):
            assert tuple(x[k] for k in ('cell','qid','seed','side'))==key
            assert all(x[k]==y[k] for k in ('cell','qid','seed','side','n','W'))
            assert y['verified']=='1'
            d,n,w = int(x['d']),int(x['n']),int(x['W'])
            assert 1<=d<=4 and 4<=n<=32 and w>0
            r = dict(qid=x['qid'],seed=int(x['seed']),side=x['side'],n=n,W=w,d=d,ERR=int(int(y['ERR'])>0))
            for name in PHYSICAL:
                prior = name in ('G','F','R','Q')
                fields = y if prior else x
                def v(k):
                    return int(fields[name+'_'+k])
                tau = [v('tau'+j) for j in '1234']
                cost,z = v('X'),v('Z')
                assert min(tau)>=0 and v('V')==sum(tau) and cost>=0
                assert sum(i*t for i,t in enumerate(tau,1))==v('W')==w+cost
                assert v('n')==n and z==4*v('V')+w+cost and 1<=v('peak')<=4
                assert cost==v('cancel_work')+v('waste') and v('finished')==n+v('unused')
                assert v('issued')==v('finished')+v('cancelled')<=32
                kind = name.split('_')[-1]
                if not prior:
                    assert v('same')==v('complete')==1 and v('over')==int(cost*20>w)
                    assert v('switched') in (0,1)
                    if name!='Q1' and not v('switched'):
                        assert z==r['G'][1] and cost==0
                    if n==4 and name!='Q1':
                        assert v('switched')==0
                    if kind!='Q':
                        assert v('promoted')+cost==v('S')
                else:
                    assert v('same_stop')==v('same_winner')==1
                if kind!='Q':
                    assert v('issued')<=n+1
                if name=='G':
                    assert not cost
                if kind in ('F','R'):
                    assert 20*cost<=w and not v('violation') and v('V')<=sum(r['G'][2:6])
                    assert 41*max(0,z-r['G'][1])<=r['G'][1] and (kind!='F' or 20*v('S')<=w)
                pauses,resumes = (v('pauses'),v('resumes')) if kind in ('F','R') else (0,0)
                r[name] = (cost,z,*tau,int(cost*20>w),pauses,resumes)
            assert x['D_F_switched']==x['D_Q1_switched']==x['D_Q_switched']==x['D_R_switched']
            assert x['P4_F_switched']==x['P4_Q1_switched']==x['P4_Q_switched']
            rows.append(r)
    return sorted(rows,key=lambda x:(x['qid'],x['seed'],x['side']))


def vector(key,r):
    return r[ROUTES[key][r['d']-1] if key in ROUTES else key]


def totals(rows):
    # Build the mapping vectors from d buckets, including empty ones.
    by = defaultdict(list)
    for r in rows:
        by[r['d']].append(r)
    bucket = {}
    for d in range(1,5):
        for m in PHYSICAL:
            bucket[d,m] = list(map(sum,zip(*(r[m] for r in by[d])))) if by[d] else [0]*len(FIELDS)
    result = {}
    for k in PHYSICAL+list(ROUTES):
        opts = ROUTES.get(k,[k]*4)
        result[k] = list(map(sum,zip(*(bucket[i,t] for i,t in enumerate(opts,1)))))
    return result


def weighted(z,t,k):
    return z['p']*t[z['i']][k]+(z['q']*t[z['j']][k] if z['q'] else 0)


def choose(stats,names,clock=None):
    costs = {}
    for m,a in stats.items():
        time = a[1] if clock is None else sum(k*t for k,t in zip(clock,a[2:6]))
        costs[m] = (a[0],time)
    z = optimum(names,costs,stats['R'][0])
    g,r = costs['G'][1],costs['R'][1]
    assert weighted(z,stats,0)==z['cost'] and z['slack']>=0
    return dict(**z,cap=stats['R'][0],G=g,R=r,J=ratio(z['Z']-r,g),risk=weighted(z,stats,6))


def levels(out,c,group,t):
    mixes = {}
    for level,n in LEVELS.items():
        z = choose(t,LIB[:n])
        mixes[level] = z
        out['mixtures'].append(dict(cell=c,subset=group,level=level,**z))
    result = {f'J{i}':m['J'] for i,m in enumerate(mixes.values())}
    for i in range(1,4):
        drop = result[f'J{i-1}']-result[f'J{i}']
        assert drop>=0
        result[f'drop{i}'] = drop
    return result,mixes


def split(rows):
    groups = defaultdict(list)
    for r in rows:
        groups['qid',r['qid']].append(r)
        groups['side',r['side']].append(r)
        groups['d',r['d']].append(r)
        groups['ERR',r['ERR']].append(r)
    for d in range(1,5):
        groups['d',d]
    for bit in (0,1):
        groups['ERR',bit]
    for lo,hi,label in [(4,4,'4'),(5,8,'5-8'),(9,16,'9-16'),(17,31,'17-31'),(32,32,'32')]:
        groups['n',label] = [r for r in rows if lo<=r['n']<=hi]
    return groups


def med(part,m,z=None):
    values = []
    for r in part:
        cost = vector(m,r)[1] if z is None else z['p']*vector(z['i'],r)[1]+(z['q']*vector(z['j'],r)[1] if z['q'] else 0)
        values.append(ratio(cost-r['R'][1],r['G'][1]))
    return median(values) if values and NA not in values else NA


def decompose(part,t,mixes,den):
    rec = dict(rows=len(part),G_Z=t['G'][1],R_Z=t['R'][1],R_X=t['R'][0],
               A=ratio(t['G'][1]-t['R'][1],t['G'][1]))
    for lev,z in mixes.items():
        time = weighted(z,t,1)
        rec.update({lev+'_Z':time,lev+'_X':weighted(z,t,0),lev+'_risk':weighted(z,t,6),
                    lev+'_contrib':ratio(time-t['R'][1],den)})
    rec['B3_local_gap'] = ratio(rec['B3_Z']-t['R'][1],t['G'][1])
    rec['median_gap'] = med(part,None,mixes['B3'])
    return rec


def risk_row(c,group,part,m,t,den,z=None):
    v = t[m] if z is None else [weighted(z,t,i) for i in range(len(FIELDS))]
    return dict(cell=c,group=group,name=m,rows=len(part),**dict(zip(FIELDS,v)),T_mean=ratio(v[1],5*len(part)),
                X_mean=ratio(v[0],len(part)),risk_rate=ratio(v[6],len(part)),
                gap=ratio(v[1]-t['R'][1],t['G'][1]),contribution=ratio(v[1]-t['R'][1],den),
                gap_median=med(part,m,z),time_ratio=ratio(v[1],t['G'][1]))


def diagnostics(c,rows,out):
    for group,part in [('all',rows),('4',[x for x in rows if x['n']==4]),('5+',[x for x in rows if x['n']>4])]:
        def status(r,m):
            delta = r['G'][1]-r[m][1]
            return 'fast' if delta>0 else 'flat' if delta==0 else 'slow'
        t = totals(part)
        for m,f in [('R','F'),('D_R','D_F')]:
            gains = [x['G'][1]-x[m][1] for x in part]
            out['mechanism'].append(dict(cell=c,group=group,name=m,rows=len(part),T_mean=ratio(t[m][1],5*len(part)),
                X=t[m][0],Z=t[m][1],pauses=t[m][7],resumes=t[m][8],max_loss5=max([0]+[-v for v in gains]),
                fast=sum(v>0 for v in gains),flat=gains.count(0),slow=sum(v<0 for v in gains),
                A=ratio(sum(gains),t['G'][1]),delta_A=ratio(t['R'][1]-t['D_R'][1],t['G'][1]),
                vs=f,time_saved=F(t[f][1]-t[m][1],5),extra=t[m][0]-t[f][0]))
        for a,b in product(['fast','flat','slow'],repeat=2):
            out['transition'].append(dict(cell=c,group=group,R=a,D_R=b,
                rows=sum(status(r,'R')==a and status(r,'D_R')==b for r in part)))


def examples(c,rows,mix,out):
    groups = defaultdict(list)
    for r in rows:
        g,z,dr = [r[k][1] for k in ('G','R','D_R')]
        b = mix['p']*vector(mix['i'],r)[1]+(mix['q']*vector(mix['j'],r)[1] if mix['q'] else 0)
        for k,ok,loss in [('R_loses_B3',z>b,z-b),('R_beats_B3',z<b,z-b),('R_ties_B3',z==b,z-b),
                ('R_loses_G',z>g,z-g),('D_R_loses_R',dr>z,dr-z),('D_R_beats_R',dr<z,dr-z),
                ('protected_four',r['n']==4 and dr==g,z-dr),('R_loses_F',z>r['F'][1],z-r['F'][1]),
                ('D_R_loses_D_F',dr>r['D_F'][1],dr-r['D_F'][1])]:
            group = groups[k]
            if ok:
                group.append((r,b,loss))
        for m in PHYSICAL:
            for suffix,ok in [('over',r[m][6]),('slower_G',r[m][1]>g)]:
                group = groups[m+'_'+suffix]
                if ok:
                    group.append((r,b,r[m][1]-g))
    for k,items in groups.items():
        for pick in ('first','max_loss'):
            r,b,loss = (items[0] if pick=='first' else max(items,key=lambda t:t[-1])) if items else ({},NA,NA)
            out['examples'].append(dict(cell=c,case=k,selection=pick,rows=len(items),
                **{f:r.get(f,NA) for f in ('qid','seed','side','d','n','W')},B3_Z=b,loss5=loss,
                **{m+'_'+key:r[m][j] if r else NA for m in PHYSICAL for j,key in enumerate(('X','Z'))}))


def summarize(c,rows,out):
    assert len(rows)==6000
    total = totals(rows)
    den = total['G'][1]
    main,mix = levels(out,c,'all',total)
    if c=='H4':
        assert main['J0']==F(745346333278502,44348798703428767)
    for i,name in enumerate(LIB):
        v = total[name]
        out['policies'].append(dict(cell=c,index=i,name=name,hard=int(name in HARD),
                **{'d'+str(j):m for j,m in enumerate(ROUTES.get(name,[name]*4),1)},
                **dict(zip(FIELDS,v)),T_mean=ratio(v[1],30000),risk_rate=ratio(v[6],6000),
                feasible=int(v[0]<=total['R'][0]),gap=ratio(v[1]-total['R'][1],den)))
    hard = choose(total,HARD)
    free = min(HARD,key=lambda m:total[m][1])
    out['mixtures'].append(dict(cell=c,subset='all',level='hard',**hard))
    base = mix['B3']
    diagnostics(c,rows,out)
    examples(c,rows,base,out)
    for k in PHYSICAL:
        out['risk'].append(risk_row(c,'all',rows,k,total,den))
    for lev,z in mix.items():
        out['risk'].append(risk_row(c,'all',rows,lev,total,den,z))
    sides,loo,contrib = {},[],defaultdict(list)
    for (group,key),part in sorted(split(rows).items()):
        t = totals(part)
        data = decompose(part,t,mix,den)
        if group=='side':
            vals,_ = levels(out,c,key,t)
            sides[key] = vals['J3']
        if group=='qid':
            assert len(part)==200
            out['question_pairs'].append(dict(cell=c,qid=key,**data))
            rest = {m:[a-b for a,b in zip(total[m],v)] for m,v in t.items()}
            result,sub = levels(out,c,'omit'+key,rest)
            loo.append(result['J3'])
            out['leave_one_out'].append(dict(cell=c,excluded=key,**result,**sub['B3']))
        else:
            out['strata'].append(dict(cell=c,group=group,value=key,**data))
        if group=='d':
            for name in PHYSICAL:
                out['risk'].append(risk_row(c,'d'+str(key),part,name,t,den))
            for lev,z in mix.items():
                out['risk'].append(risk_row(c,'d'+str(key),part,lev,t,den,z))
        for lev in mix:
            contrib[group,lev].append(data[lev+'_contrib'])
    for (_,lev),a in contrib.items():
        assert sum(a)==mix[lev]['J']
    clocks = []
    for f in sorted(points(F(5,2))):
        v = choose(total,LIB,f)
        clocks.append(v['J'])
        out['envelope'].append(dict(cell=c,f=' '.join(map(str,f)),**v))
    assert len(clocks)==8 and len(loo)==30
    low = min(loo)
    checks = dict(magnitude=main['J3']>=F(1,100),sideA=sides['A']>0,sideB=sides['B']>0,delete=low>0)
    out['decision'].append(dict(cell=c,role='primary' if c=='H4' else 'direction',rows=len(rows),
         A=ratio(den-total['R'][1],den),G_Z=den,R_Z=total['R'][1],R_X=total['R'][0],**main,
         J3_A=sides['A'],J3_B=sides['B'],loo_min=low,loo_positive=sum(j>0 for j in loo),worst=min(clocks),
         i=base['i'],j=base['j'],p=base['p'],q=base['q'],risk=base['risk'],median_gap=med(rows,None,base),
         hard_J=hard['J'],free=free,free_Z=total[free][1],free_X=total[free][0],
         free_J=ratio(total[free][1]-total['R'][1],den),**checks,
         primary=all(checks.values()) if c=='H4' else NA,follow=NA))


def build(root):
    assert __debug__
    assert {p.name for p in (root/'repeat').glob('*.csv')}=={f'{c}-b{i}.csv' for c in CELLS for i in range(4)}
    out = defaultdict(list)
    for c in CELLS:
        summarize(c,load(root,c),out)
    h,a,k,_ = out['decision']
    h['follow'] = h['primary'] and a['J3']>0 and k['J3']>0 and h['worst']>0
    return out


def encode(rows):
    f = io.StringIO(newline='')
    w = csv.DictWriter(f,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


if __name__=='__main__':
    root = Path('reports/013')
    out = build(root)
    for name,rows in out.items():
        assert encode(rows)==(root/(name+'.csv')).read_bytes(),name
    print('Public exact match',len(out),'primary',out['decision'][0]['primary'],'follow',out['decision'][0]['follow'])
