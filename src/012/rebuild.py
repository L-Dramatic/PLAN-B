"""Standard-library, read-only reconstruction from anonymous PLAN-B 012 shards."""
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
import csv,io,re
from simplex import optimize
from planes import points,solve

CELLS = ('H4','A4','H1','A1')
MODES = 'GFRQ'
NA = 'NA'


def ratio(a,b):
    return F(a,b) if b else NA


def audit(r):
    n,w = r['n'],r['W']
    assert 4<=n<=32 and w>0 and r['verified']==1 and r['P_Z']==4*r['P_V']+w
    assert r['G_V']<=r['P_V']<=w and r['G_X']==0 and r['G_issued']==n
    for m in MODES:
        def get(k):
            return r[m+'_'+k]
        assert get('same_stop')==get('same_winner')==1 and get('n')==n
        assert n<=get('finished')<=get('issued')<=32 and 1<=get('peak')<=4
        assert get('unused')==get('finished')-n and get('cancelled')==get('issued')-get('finished')
        assert get('X')==get('W')-w==get('waste')+get('cancel_work')>=0
        tau = [get('tau'+j) for j in '1234']
        assert min(tau)>=0 and sum(tau)==get('V') and sum(i*t for i,t in enumerate(tau,1))==get('W')
        assert get('Z')==4*get('V')+get('W')
        assert get('T30')==sum(t*k for t,k in zip(tau,[30,40,45,48]))
        assert get('gain5')==r['G_Z']-get('Z') and get('loss5')==max(0,-get('gain5'))
        if m in 'FR':
            assert get('issued')<=n+1 and get('X')==get('U')<=w//20
            assert get('S')==get('promoted')+get('U') and (m=='R' or 20*get('S')<=w)
            assert get('violation')==get('finish_late')==0 and get('V')<=r['G_V']
            assert get('gain5')==4*(r['G_V']-get('V'))-get('X')>=-get('X')
            assert 0<=get('resumes')<=get('pauses')
    assert r['F_minus_R_Z']==r['F_Z']-r['R_Z'] and r['R_minus_F_X']==r['R_X']-r['F_X']


def load(root,c):
    data = []
    ids = None
    for b in range(4):
        with (root/'repeat'/f'{c}-b{b}.csv').open(encoding='utf8',newline='') as file:
            block = list(csv.DictReader(file))
        if ids is None:
            ids = sorted(set(r['qid'] for r in block))
        assert len(ids)==30 and all(re.fullmatch('[0-9a-f]{16}',q) for q in ids)
        keys = [(c,q,i,s) for q in ids for i in range(b*25,b*25+25) for s in 'AB']
        for raw,k in zip(block,keys,strict=True):
            r = {j:v if j in ('cell','qid','side') else int(v) for j,v in raw.items()}
            assert (r['cell'],r['qid'],r['seed'],r['side'])==k
            audit(r)
            data.append(r)
    return sorted(data,key=lambda r:(r['qid'],r['seed'],r['side']))


def stats(rows):
    d = dict(rows=len(rows))
    names = ['n','W','P_V','P_Z','F_minus_R_Z','R_minus_F_X']
    for m in MODES:
        names += [m+'_'+k for k in 'V Z W X T30 issued finished cancelled unused simultaneous'.split()]
        if m in 'FR':
            names += [m+'_'+k for k in 'S promoted pauses resumes'.split()]
    for key in names:
        d[key] = sum(r[key] for r in rows)
    for left,right in ['GF','GR','GQ','FR']:
        vals = [r[left+'_Z']-r[right+'_Z'] for r in rows]
        k = left+right
        d[k+'_fast'] = sum(v>0 for v in vals)
        d[k+'_flat'] = vals.count(0)
        d[k+'_slow'] = sum(v<0 for v in vals)
        d[k+'_max_loss5'] = max([0]+[-v for v in vals]) if vals else NA
    d['A'] = ratio(d['G_Z']-d['R_Z'],d['G_Z'])
    return d


def describe(c,rows,m):
    size = len(rows)
    a = dict(cell=c,method=m,rows=size)
    for k in 'W X V Z T30'.split():
        values = sorted(r[m+'_'+k] for r in rows)
        a[k] = sum(values)
        a[k+'_mean'] = F(a[k],size)
        for p in [50,95,99]:
            a[k+'_p'+str(p)] = values[(p*size+99)//100-1]
    for k in 'issued finished cancelled unused waste cancel_work simultaneous start_early finish_early finish_late advance gain5'.split():
        a[k] = sum(x[m+'_'+k] for x in rows)
    a['extra_starts'] = a['issued']-sum(r['n'] for r in rows)
    a['peak'] = max(r[m+'_peak'] for r in rows)
    a['X_over_W_max'] = max(F(r[m+'_X'],r['W']) for r in rows)
    for k in 'S U promoted pauses resumes transfers paused_promo isolated'.split():
        a[k] = sum(r[m+'_'+k] for r in rows) if m in 'FR' else NA
    a['violation'] = max(r[m+'_violation'] for r in rows) if m in 'FR' else NA
    a.update(fast=sum(r[m+'_gain5']>0 for r in rows),flat=sum(r[m+'_gain5']==0 for r in rows),
             slow=sum(r[m+'_gain5']<0 for r in rows),max_loss5=max(r[m+'_loss5'] for r in rows))
    a['T_mean'] = a['Z_mean']/5
    a['example_mean'] = a['T30_mean']/30
    return a


def group_mix(out,c,label,x):
    choices,best,simple = optimize(x)
    for v in choices:
        out['mixtures'].append(dict(cell=c,subset=label,cap=x['R_X'],**v,optimal=int(v==best),
                                     GQ_best=int(v==simple),residual=best['Z']-v['Z']))
    g = x['G_Z']
    return dict(best=best['point'],B_Z=best['Z'],B_X=best['X'],slack=best['slack'],
                J=ratio(best['Z']-x['R_Z'],g),GQ=simple['point'],GQ_Z=simple['Z'],GQ_X=simple['X'],
                J_GQ=ratio(simple['Z']-x['R_Z'],g))


def examples(c,rows):
    categories = defaultdict(list)
    for x in rows:
        diff = x['F_minus_R_Z']
        extra = x['R_minus_F_X']
        for name,test in [('more_only',extra>0 and x['F_V']==x['R_V']),('faster_F',diff>0),
                   ('slower_F',diff<0),('slower_G',x['R_gain5']<0),('flat_G',x['R_gain5']==0),
                   ('flat_F',diff==0),('virtual_gain_F',x['R_V']<x['F_V']),
                   ('virtual_loss_F',x['R_V']>x['F_V']),('R_more_no_gain',extra>0 and diff<=0),
                   ('R_released_gain',diff>0 and x['R_promoted']>0)]:
            group = categories[name,'F' if name not in ('slower_G','flat_G') else 'G','R']
            if test:
                group.append(x)
        for m in 'FRQ':
            for name,ok in [('unused',x[m+'_unused']),('partial_cancel',x[m+'_cancel_work']),
                            ('paused_promotion',x.get(m+'_paused_promo'))]:
                if m=='Q' and name=='paused_promotion':
                    continue
                group = categories[m+'_'+name,'G',m]
                if ok:
                    group.append(x)
    for (name,base,m),part in categories.items():
        for selection in ('first','largest_loss'):
            def loss(x):
                return x[m+'_Z']-x[base+'_Z']
            pick = (part[0] if selection=='first' else max(part,key=loss)) if part else {}
            cols = 'qid seed side n W G_V G_Z F_V F_Z F_X R_V R_Z R_X Q_Z R_promoted R_resumes'.split()
            yield dict(cell=c,case=name,ref=base,method=m,selection=selection,count=len(part),
                       loss5=loss(pick) if pick else NA,**{k:pick.get(k,NA) for k in cols})


def reduce_cell(c,rows,out):
    assert len(rows)==6000
    allrow = stats(rows)
    for m in MODES:
        out['summary'].append(describe(c,rows,m))
    out['examples'].extend(examples(c,rows))
    group = defaultdict(list)
    byq = defaultdict(list)
    for r in rows:
        byq[r['qid']].append(r)
        group['side',r['side']].append(r)
        group['ERR',int(r['ERR']>0)].append(r)
    for bit in (0,1):
        group['ERR',bit]
    for low,hi,k in [(4,4,'4'),(5,8,'5-8'),(9,16,'9-16'),(17,31,'17-31'),(32,32,'32')]:
        group['n',k] = [r for r in rows if low<=r['n']<=hi]
    full = group_mix(out,c,'all',allrow)
    sides = {}
    for (kind,value),part in sorted(group.items()):
        sums = stats(part)
        if kind=='side':
            sides[value] = group_mix(out,c,value,sums)
        out['strata'].append(dict(cell=c,kind=kind,value=value,**sums,
                                  **(sides[value] if kind=='side' else {k:NA for k in full})))
    removals = []
    qrows = []
    for q,rs in sorted(byq.items()):
        assert len(rs)==200
        qr = stats(rs)
        out['question_pairs'].append(dict(cell=c,qid=q,**qr))
        qrows.append(qr)
        core = ['rows','n','W']+[m+'_'+k for m in MODES for k in ('X','Z')]
        sub = {k:allrow[k]-qr[k] for k in core}
        mix = group_mix(out,c,'omit'+q,sub)
        removals.append(mix['J'])
        out['leave_one_out'].append(dict(cell=c,excluded=q,**sub,A=ratio(sub['G_Z']-sub['R_Z'],sub['G_Z']),**mix))
    for m in MODES:
        for key in ('X','Z'):
            k = m+'_'+key
            assert sum(F(q[k],200) for q in qrows)/30==F(allrow[k],6000)
    occ = {m:[sum(x[m+'_tau'+j] for x in rows) for j in '1234'] for m in MODES}
    r = F(5,2)
    low,arg = solve(occ['G'],occ['R'],r)
    for v in sorted(points(r)):
        ts = {m:sum(x*y for x,y in zip(v,occ[m])) for m in MODES}
        out['envelope'].append(dict(cell=c,f=' '.join(map(str,v)),**ts,
                                    rate=ratio(ts['G']-ts['R'],ts['G']),worst=int(v==arg)))
    a,j = allrow['A'],full['J']
    gain = allrow['G_Z']-allrow['R_Z']
    worst = min(removals) if NA not in removals else NA
    pos = lambda t:t!=NA and t>0
    tests = dict(J_ok=j!=NA and j>=F(1,100),A_ok=a!=NA and a>=F(1,50),
                 sideA_ok=pos(sides['A']['J']),sideB_ok=pos(sides['B']['J']),loo_ok=pos(worst))
    out['decision'].append(dict(cell=c,role='primary' if c=='H4' else 'direction',**allrow,**full,
           J_A=sides['A']['J'],J_B=sides['B']['J'],loo_min=worst,loo_positive=sum(map(pos,removals)),
           min_curve=low,resume_offset=ratio(gain,5*allrow['R_resumes']) if gain>0 else NA,
           equal_rate=ratio(allrow['G_V']-allrow['R_V'],allrow['G_V']),
           example_rate=ratio(allrow['G_T30']-allrow['R_T30'],allrow['G_T30']),
           margin_J=j-F(1,100) if j!=NA else NA,margin_A=a-F(1,50) if a!=NA else NA,
           **tests,primary=all(tests.values()) if c=='H4' else NA,follow=NA))


def build(root):
    assert __debug__
    assert {p.name for p in (root/'repeat').glob('*.csv')}=={f'{c}-b{b}.csv' for c in CELLS for b in range(4)}
    out = defaultdict(list)
    for c in CELLS:
        reduce_cell(c,load(root,c),out)
    d = {x['cell']:x for x in out['decision']}
    h = d['H4']
    h['follow'] = h['primary'] and all(d[k]['J']!=NA and d[k]['J']>0 for k in ('H1','A4')) and h['min_curve']!=NA and h['min_curve']>0
    return out


def encode(rows):
    f = io.StringIO(newline='')
    w = csv.DictWriter(f,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


if __name__=='__main__':
    root = Path('reports/012')
    out = build(root)
    for name,rows in out.items():
        assert encode(rows)==(root/(name+'.csv')).read_bytes(),name
    print('Public exact match',len(out),'primary',out['decision'][0]['primary'],'follow',out['decision'][0]['follow'])
