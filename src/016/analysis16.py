"""Direct row choices and independently regrouped benchmarks for PLAN-B 016."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import product
import counts

FIXED = list('ELURISG')
METHODS = ['T']+FIXED+['H','HU']
TIES = ('0011','0101','0110')
FLAGS = ('no','err','empty','zero','equal','crossing')
NA = 'NA'


def rate(n,d):
    return F(n,d) if d else NA


def fmt(x):
    return format(x,'.9f') if x!=NA else NA


def key(r,j):
    return r['h'] if j=='H' else r['h']+str(r['u'])


def policies(ties,clean=False):
    audit = {}
    for j in ('H','HU'):
        parts = defaultdict(list)
        for r in ties:
            parts[key(r,j)].append(r)
        for h,u in product(TIES,[''] if j=='H' else '0123'):
            s = h+u
            rows = parts[s]
            e = sum(r['yE'] for r in rows)
            l = sum(r['yE'] if clean and r['flag'] else r['yL'] for r in rows)
            a,b = [sum(r['yL']-r['yE'] for r in rows if r['low']==g and not(clean and r['flag'])) for g in [1,0]]
            audit[s] = (len(rows),e,l,a,-b,int(l>e))
    return audit


def evaluate(n,cost,base,ties,clean=False):
    strat = policies(ties,clean)
    k = dict.fromkeys(METHODS,base)
    for r in ties:
        e,l = r['yE'],r['yL']
        if clean and r['flag']:
            l = e
        for j in METHODS:
            if j=='U':
                k[j] += F(e+l,2)
            else:
                choose = strat[key(r,j)][-1] if j in ('H','HU') else r[j]
                k[j] += l if choose else e
    for j in ('H','HU'):
        assert k['T']-k[j]==sum(min(v[3:5]) for s,v in strat.items() if len(s)==(4 if j=='H' else 5))
    best = max(k[j] for j in METHODS[1:])
    return n,cost,k,strat,F(100*(k['T']-best),n)


def direct(rows):
    scopes = {'all':rows,'clean':rows}
    by = defaultdict(list)
    for r in rows:
        by[r['qid']].append(r)
        scopes.setdefault('side'+r['side'],[]).append(r)
        scopes.setdefault('fold'+str(r['fold']) if r['cell']=='D' else r['cell'],[]).append(r)
    def reduce(part):
        return len(part),sum(x['C4'] for x in part),sum(x['yE'] for x in part if not x['tie']),[x for x in part if x['tie']]
    out = {s:evaluate(*reduce(t),clean=s=='clean') for s,t in scopes.items()}
    n,c,z,t = reduce(rows)
    for q,part in sorted(by.items()):
        m,b,g,_ = reduce(part)
        out['omit'+q] = evaluate(n-m,c-b,z-g,[r for r in t if r['qid']!=q])
    return out


def leaders(k,methods):
    return [j for j in methods if k[j]==max(k[t] for t in methods)]


def decision(stage,results):
    n,c,k,_,j = results['all']
    omit = {s[4:]:x[-1] for s,x in results.items() if s.startswith('omit')}
    lo,hi = min(omit.values()),max(omit.values())
    a,b,clean = (results[s][-1] for s in ('sideA','sideB','clean'))
    cell = {}
    if stage=='V':
        for name in ('H4','A4'):
            v = results[name][2]
            cell[name] = v['T']-v['E']
    passed = j>=F(1,4) and lo>0 and clean>0 and (min(a,b)>0 if stage=='D' else min(cell.values())>0)
    return dict(stage=stage,N=n,tokens=c,T=k['T'],best='|'.join(leaders(k,METHODS[1:])),
                best_fixed='|'.join(leaders(k,FIXED)),delta=k['T']-max(k[m] for m in METHODS[1:]),
                J=j,J_display=fmt(j),sideA=a,sideB=b,clean=clean,minimum=lo,maximum=hi,
                worst='|'.join(sorted(q for q,v in omit.items() if v==lo)),
                positive=sum(v>0 for v in omit.values()),negative=sum(v<0 for v in omit.values()),
                zero=sum(v==0 for v in omit.values()),H4_vs_E=cell.get('H4',NA),A4_vs_E=cell.get('A4',NA),
                passed=passed)


def support(rows):
    t = [x for x in rows if x['tie']]
    return [dict(band=b,n=len(g),questions=len({x['qid'] for x in g}))
            for b,g in [('low',[x for x in t if x['low']]),('high',[x for x in t if not x['low']])]]


def enough(table):
    return len(table)==2 and all(s['n']>=30 and s['questions']>=5 for s in table)


def score_tables(stage,rows,results):
    out = defaultdict(list)
    d = decision(stage,results)
    out['decision'].append(d)
    for scope,(n,c,k,st,j) in results.items():
        summary = dict(stage=stage,scope=scope,N=n,tokens=c,**k,best='|'.join(leaders(k,METHODS[1:])),
                       best_fixed='|'.join(leaders(k,FIXED)),J=j,J_display=fmt(j))
        out['leave_one_out' if scope.startswith('omit') else 'main'].append(summary)
        for m in METHODS:
            out['baselines'].append(dict(stage=stage,scope=scope,method=m,N=n,correct=k[m],
                accuracy=F(k[m],n),accuracy_pct=fmt(F(100*k[m],n)),T_minus=k['T']-k[m],
                diff_pp=F(100*(k['T']-k[m]),n),strongest=int(m in leaders(k,METHODS[1:]))))
        for s,(size,e,l,a,b,x) in st.items():
            out['identity'].append(dict(stage=stage,scope=scope,h=s[:4],u=s[4:] or NA,n=size,E=e,L=l,
                low_L_E=a,high_E_L=b,choose_L=x,contribution=min(a,b)))
    return out


def breakdown(stage,rows,results,out):
    n,c,k,st,j = results['all']
    ties = [r for r in rows if r['tie']]
    groups = [('all',ties)]
    for field,values in [('h',TIES),('u',range(4)),('side','AB'),('fold',range(5)) if stage=='D' else ('cell',['H4','A4'])]:
        groups += [(field+str(v),[r for r in ties if r[field]==v]) for v in values]
    groups += [(h+'_'+str(u),[r for r in ties if r['h']==h and r['u']==u]) for h,u in product(TIES,range(4))]
    for flag in FLAGS+('flag',):
        subset = [r for r in rows if r[flag]]
        part = [r for r in subset if r['tie']]
        groups.append((flag,part))
        out['anomalies'].append(dict(stage=stage,flag=flag,rows=len(subset),ties=len(part),
            tokens=sum(r['C4'] for r in subset),T_vs_E=sum(r['yL']-r['yE'] for r in part if r['T'])))
    for label,g in groups:
        for band,t in [('both',g),('low',[r for r in g if r['low']]),('high',[r for r in g if not r['low']])]:
            q = Counter(r['qid'] for r in t)
            sz = len(t)
            e,l = [sum(r[j] for r in t) for j in ('yE','yL')]
            out['groups'].append(dict(stage=stage,group=label,band=band,n=sz,questions=len(q),
                max_share=rate(max(q.values(),default=0),sz),E=e,L=l,neither=sz-e-l,
                L_minus_E=rate(l-e,sz),coverage=rate(l+e,sz),L_if_present=rate(l,l+e,)))
    for r in rows:
        for m in ['H','HU']:
            r[m] = st[key(r,m)][-1] if r['tie'] else 0
        r['change'] = r['T']
        r['fix'] = int(r['T']==1 and r['yL']==1)
        r['harm'] = int(r['T']==1 and r['yE']==1)
        r['wrong'] = r['T']-r['fix']-r['harm']
    def y(r,m):
        if not r['tie']:
            return r['yE']
        return F(r['yE']+r['yL'],2) if m=='U' else (r['yL'] if r[m] else r['yE'])
    ordered = sorted(rows,key=lambda r:(r['qid'],r['seed'],r['side']))
    for m in METHODS[1:]:
        z = Counter()
        first = {}
        for r in ordered:
            for action,weight in ([(0,F(1,2)),(1,F(1,2))] if m=='U' and r['tie'] else [(r[m],1)]):
                cat = 'same' if action==r['T'] else 'fix' if y(r,'T') else 'harm' if (r['yL'] if action else r['yE']) else 'wrong'
                z[cat] += weight
                first.setdefault(cat,r)
        assert sum(z.values())==n and z['fix']-z['harm']==k['T']-k[m]
        out['changes'].append(dict(stage=stage,against=m,**{a:z[a] for a in ('fix','harm','wrong','same')}))
        for a in ['fix','harm','wrong']:
            r = first.get(a,{})
            out['examples'].append(dict(stage=stage,against=m,case=a,count=z[a],
                **{v:r.get(v,NA) for v in ['qid','seed','side','h','u','C4','T','yE','yL','flag']}))
    by = defaultdict(list)
    for r in rows:
        by[r['qid']].append(r)
    for q,g in sorted(by.items()):
        low,high = [[r for r in g if r['tie'] and r['low']==v] for v in [1,0]]
        a,b = len(low),len(high)
        x,z = [sum(r['yL']-r['yE'] for r in t) for t in (low,high)]
        diff = {m:sum(y(r,'T')-y(r,m) for r in g) for m in METHODS[1:]}
        out['questions'].append(dict(stage=stage,qid=q,cell=g[0]['cell'],fold=g[0]['fold'],n=len(g),
            low=a,high=b,low_delta=x,high_delta=z,r=F(x,a)-F(z,b) if a*b else NA,
            w=F(a*b,a+b) if a*b else 0,**diff))
    for m in METHODS[1:]:
        assert sum(x[m] for x in out['questions'])==k['T']-k[m]
        for what,op in [('max',max),('min',min)]:
            value = op(x[m] for x in out['questions'])
            out['extremes'].append(dict(stage=stage,against=m,kind=what,delta=value,
                questions='|'.join(x['qid'] for x in out['questions'] if x[m]==value)))
    for minimum in [1,5]:
        part = [z for z in out['questions'] if min(z['low'],z['high'])>=minimum]
        w = sum(z['w'] for z in part)
        out['within'].append(dict(stage=stage,min_per_band=minimum,questions=len(part),
            low=sum(z['low'] for z in part),high=sum(z['high'] for z in part),weight=w,
            max_share=rate(max((z['w'] for z in part),default=0),w),
            hhi=rate(sum(z['w']**2 for z in part),w*w),mean=rate(sum(z['r'] for z in part),len(part)),
            weighted=rate(sum(z['r']*z['w'] for z in part),w)))
