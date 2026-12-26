"""Public exact reconstruction from anonymized 015 shards, standard library only."""
from fractions import Fraction as F
from decimal import Decimal,localcontext
from pathlib import Path
from collections import Counter,defaultdict
from itertools import product
import csv,io,re
import primal,dual

NA = 'NA'
H = [''.join(x) for x in product('0123',repeat=4)
     if x[0]=='0' and all(int(x[i])<=1+int(max(x[:i])) for i in range(1,4))]
HU = [k+'_'+str(u) for k in H for u in range(4)]
assert len(H)==15 and len(HU)==60


def ratio(x,y):
    return F(x,y) if y else NA


def show(x):
    if x==NA:
        return NA
    with localcontext() as ctx:
        ctx.prec = 55
        return format(Decimal(x.numerator)/Decimal(x.denominator),'.9f')


def encode(rows):
    f = io.StringIO(newline='')
    w = csv.DictWriter(f,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


def load(root):
    paths = sorted((root/'repeat').glob('*.csv'))
    assert [p.name for p in paths]==[f'f{f}-b{b}.csv' for f in range(5) for b in range(4)]
    rows = []
    qs = {}
    for p in paths:
        f,b = int(p.name[1]),int(p.name[4])
        with p.open(encoding='utf8',newline='') as stream:
            items = list(csv.DictReader(stream))
        ids = sorted({r['qid'] for r in items})
        assert len(ids)==40 and all(re.fullmatch('[0-9a-f]{16}',q) for q in ids)
        assert qs.setdefault(f,ids)==ids
        expected = [(q,f,i,s) for i in range(25*b,25*b+25) for s in 'AB' for q in ids]
        for raw,key in zip(items,expected,strict=True):
            r = {k:v if k in ('qid','side','h','h0') else int(v) for k,v in raw.items()}
            assert (r['qid'],r['fold'],r['seed'],r['side'])==key
            assert r['h'] in H and r['h0'] in H and 0<=r['u']<=3 and r['matched']==1
            assert r['C4']%4==0 and 0<=r['C4']<=r['C32'] and r['C32']-r['C4']==r['c']
            assert r['free']==int(r['c']==0)
            assert all(r[k] in (0,1) for k in ('y4','y32','y0','tie4','tie32','tie0','same','absent','fix','harm','wrong_switch'))
            assert r['y32']-r['y4']==r['d']==r['fix']-r['harm']
            assert r['fix']+r['harm']+r['same']+r['wrong_switch']==1
            assert not r['same'] or r['d']==0
            for name in ('p0','original_p0'):
                a,d = r[name+'_num'],r[name+'_den']
                assert d>0 and 0<=a<=d and (not r['absent'] or not a)
            for name,flag in [('h','tie4'),('h0','tie0')]:
                counts = list(Counter(r[name]).values())
                assert r[flag]==int(counts.count(max(counts))>1)
            assert not r['absent'] or not (r['y0'] or r['y4'] or r['y32'])
            rows.append(r)
    assert len({r['qid'] for r in rows})==200 and len(rows)==40000
    assert sum(r['C32'] for r in rows)==8689169360 and sum(r['y32'] for r in rows)==30815
    assert sum(r['h0']=='0000' for r in rows)==23143
    return rows


def check_solutions(a,b):
    assert a.keys()==b.keys() and len(a)==210
    count = 0
    for k,t in a.items():
        other = b[k]
        assert all(t[j]==other[j] for j in ('N','Y','T','M','b')),(k,'max')
        for x,y in zip(t['curve'],other['curve'],strict=True):
            assert x[:3]==y and x[1]<=x[2],(k,'knot')
            count += 1
    return count


def row(group,t,pt):
    b,g,h,x,y = pt
    N,Y,base = t['N'],t['Y'],t['T']
    A,B = F(Y+g,N),F(Y+h,N)
    count = group=='count'
    common = 0 if count else base
    rec = dict(group=group,unit='requests' if count else 'tokens',N=N,Y4=Y,base_tokens=base,
               b_max=t['curve'][-1][0],b=b,b_mean=F(b,N),cap=common+b,cap_mean=F(common+b,N))
    for k,val,gain,paid in [('H',A,g,x),('HU',B,h,y)]:
        for field,v in dict(gain=gain,correct=Y+gain,accuracy=val,pct=show(100*val),extra=paid,
                            spent=common+paid,spent_mean=F(common+paid,N),unused=b-paid).items():
            rec[k+'_'+field] = v
    return dict(**rec,gap_pp=100*(B-A),gap_display=show(100*(B-A)))


def decision(data):
    t = data['all']
    rec = row('all',t,next(z for z in t['curve'] if z[0]==t['b']))
    M = t['M']
    assert M==rec['gap_pp']
    lo = [v['M'] for k,v in data.items() if k.startswith('omit')]
    assert len(lo)==200
    sides = [data[s]['M'] for s in 'AB']
    strict = data['strict']['M']
    count = data['count']['M']
    robust = min(sides+[min(lo),strict])>=F(1,4)
    verdict = 'stop' if M<F(1,2) else ('discuss' if robust else 'pause')
    return dict(**rec,M=M,A=sides[0],B=sides[1],loo_min=min(lo),loo_max=max(lo),
                loo_ge_quarter=sum(x>=F(1,4) for x in lo),strict=strict,count=count,
                meets_half=M>=F(1,2),robust=robust,verdict=verdict)


def moments(rows,original=False):
    if not rows:
        return NA,NA
    field = 'original_p0' if original else 'p0'
    with localcontext() as ctx:
        ctx.prec = 60
        p = sum(Decimal(r[field+'_num'])/r[field+'_den'] for r in rows)/len(rows)
        y = Decimal(sum(r['y0' if original else 'y4'] for r in rows))/len(rows)
        return format(p,'.15f'),format(y-p,'.15f')


def state_key(r,method):
    return r['h'] if method=='H' else r['h']+'_'+str(r['u'])


def detail(rows,out,all_run):
    N = len(rows)
    sets = {}
    optimal = {}
    for name,universe in [('H',H),('HU',HU)]:
        buckets = defaultdict(list)
        for r in rows:
            buckets[state_key(r,name)].append(r)
        assert set(buckets)<=set(universe)
        sums = {s:(sum(r['c'] for r in buckets[s]),sum(r['d'] for r in buckets[s])) for s in universe}
        sets[name] = sums,primal.blocks(sums)
    for pt in all_run['curve']:
        t = row('all',all_run,pt)
        t['selected'] = int(t['b']==all_run['b'])
        for name in ('H','HU'):
            sums,plan = sets[name]
            gain,paid,probs = primal.point(sums,plan,t['b'])
            assert paid==t[name+'_extra'] and gain==t[name+'_gain']
            assert sum(probs.get(s,0)*v[0] for s,v in sums.items())==paid
            assert sum(probs.get(s,0)*v[1] for s,v in sums.items())==gain
            assert all(0<=p<=1 for p in probs.values())
            for key in sums:
                t[name+'_p_'+key] = probs.get(key,0)
            if t['selected']:
                optimal[name] = probs
        out['frontier'].append(t)
    for name in ('H','HU'):
        probs = optimal[name]
        grouped = defaultdict(list)
        for r in rows:
            grouped[state_key(r,name)].append(r)
        for s,(c,d) in sets[name][0].items():
            part = grouped[s]
            n = len(part)
            freq = Counter(r['qid'] for r in part)
            y,Y,t,f,h,switch,same = [sum(r[k] for r in part) for k in ('y4','y32','C4','fix','harm','wrong_switch','same')]
            assert d==Y-y==f-h and n==f+h+switch+same
            p0,res = moments(part)
            p = probs.get(s,0)
            out['states'].append(dict(method=name,h=s[:4],u=s[-1] if name=='HU' else NA,n=n,questions=len(freq),
                max_share=ratio(max(freq.values(),default=0),n),mean_C4=ratio(t,n),mean_c=ratio(c,n),
                y4_mean=ratio(y,n),y32_mean=ratio(Y,n),fix=f,harm=h,wrong_switch=switch,same=same,
                D=d,C=c,slope=ratio(d,c),p=p,p0_mean=p0,residual=res,
                gain_pp=F(100*p*d,N),spent=t+p*c,correct=y+p*d))
        assert sum(z['n'] for z in out['states'] if z['method']==name)==N
    for k in range(5):
        part = [r for r in rows if r['fold']==k]
        z = dict(fold=k,n=len(part))
        for name in ('H','HU'):
            prob = optimal[name]
            y = sum(r['y4']+prob.get(state_key(r,name),0)*r['d'] for r in part)
            t = sum(r['C4']+prob.get(state_key(r,name),0)*r['c'] for r in part)
            z.update({name+'_correct':y,name+'_spent':t,name+'_accuracy':F(y,len(part)),name+'_mean_cost':F(t,len(part))})
        z['contribution_pp'] = F(100*(z['HU_correct']-z['H_correct']),N)
        out['fold_fixed'].append(z)
    assert sum(z['contribution_pp'] for z in out['fold_fixed'])==all_run['M']
    for name in ('H','HU'):
        best = next(z for z in out['frontier'] if z['selected'])
        for field in ('correct','spent'):
            assert sum(z[name+'_'+field] for z in out['fold_fixed'])==best[name+'_'+field]


def diagnostics(rows,out):
    flags = 'crossing simultaneous tie4 tie32 zero_length absent free win4_No win32_No win4_ERR win32_ERR win4_empty win32_empty'.split()
    parts = [('all',rows),('original',rows)]+[('u'+str(k),[r for r in rows if r['u']==k]) for k in range(4)]
    for k in flags:
        parts.append((k,[r for r in rows if r[k]]))
    parts.append(('tie_any',[r for r in rows if r['tie4'] or r['tie32']]))
    for s in ('No','ERR','empty'):
        parts.append(('either_'+s,[r for r in rows if r['win4_'+s] or r['win32_'+s]]))
    for k,part in parts:
        n = len(part)
        p0,res = moments(part,k=='original')
        y = sum(r['y0' if k=='original' else 'y4'] for r in part)
        values = {f:sum(r[f] for r in part) if k!='original' else NA for f in ('fix','harm','wrong_switch','same','d','C4','c')}
        out['mechanism'].append(dict(group=k,n=n,early=y,accuracy=ratio(y,n),p0_mean=p0,residual=res,**values))
    ordered = sorted(rows,key=lambda r:(r['qid'],r['seed'],r['side']))
    for case in ('fix','harm','wrong_switch','crossing','simultaneous','max_c'):
        if case=='max_c':
            top = max(r['c'] for r in ordered)
            part = [r for r in ordered if r['c']==top]
        else:
            part = [r for r in ordered if r[case]]
        out['examples'].append(dict(case=case,n=len(part),**(part[0] if part else {k:NA for k in ordered[0]})))


def build(root):
    rows = load(root)
    first = primal.evaluate(rows)
    other = dual.evaluate(rows)
    knots = check_solutions(first,other)
    out = defaultdict(list)
    out['decision'].append(decision(first))
    for k,t in first.items():
        best = row(k,t,next(z for z in t['curve'] if z[0]==t['b']))
        assert best['gap_pp']==t['M']
        out['subsets'].append(best)
    detail(rows,out,first['all'])
    diagnostics(rows,out)
    return out,first,other,knots


if __name__=='__main__':
    assert __debug__
    root = Path('reports/015')
    out,_,_,knots = build(root)
    for name,items in out.items():
        assert encode(items)==(root/(name+'.csv')).read_bytes(),name
    print('Public exact match',len(out),'tables',knots,'knots',out['decision'][0]['verdict'])
