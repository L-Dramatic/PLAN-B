"""Offline reconstruction from anonymous 010 rows. No cache or network needed."""
from fractions import Fraction as F
from collections import Counter,defaultdict
from itertools import product
from store import *

EDGES = list(zip(MODES,MODES[1:]))


def ratio(a,b):
    return F(a,b) if b else 'NA'


def show(v):
    return float(v) if v!='NA' else 'NA'


def validate(x):
    n,w = x['S0_n'],x['S0_W']
    check(4<=n<=32 and w==x['S0_T'] and not x['history_error'] and not x['unsafe_issues'],'historical')
    for mode in MODES:
        def get(k):
            return x[mode+'_'+k]
        check(get('same_winner')==get('same_stop')==1 and get('n')==n and get('correct')==x['S0_correct']
              and get('correct') in (0,1) and get('issued')==get('finished')+get('cancelled')<=32
              and get('finished')>=n and 1<=get('peak')<=4 and get('idle')==4*get('T')-get('W')>=0
              and get('W')>=w and get('same_work')==int(get('W')==w)
              and 1<=get('bursts')<=get('issued') and get('certified')==(n if mode in ('B','P','G') else 0),
              'path',mode)
        if mode!='Q':
            check(get('issued')==n and get('same_work') and get('cancelled')==0,'preservation',mode)
    for a,b in EDGES:
        e = a+b
        check(x[e+'_gain']==x[a+'_T']-x[b+'_T']>=0 and 0<=x[e+'_early']<=n and x[e+'_late']==0
              and x[e+'_advance']>=x[e+'_early'] and (not x[e+'_gain'] or x[e+'_early']),'dominance',e)
    check(x['Q_issued']-n==x['extra']==x['wasted']+x['Q_cancelled'] and
          x['Q_W']-w==x['extra_work']==x['cancel_work']+x['waste_work'] and
          x['same_time_Q']==int(not x['GQ_gain']),'Q')


def readrows(root):
    rows = []
    ids = {}
    for f,b,name in chunks():
        data = records(root/'repeat'/(name+'.csv'))
        qs = sorted({x['qid'] for x in data})
        check(len(qs)==40 and ids.setdefault(f,qs)==qs,'partition')
        expected = [(q,f,j,s) for j in range(b*25,b*25+25) for s in 'AB' for q in qs]
        for x,tag in zip(data,expected,strict=True):
            x = {k:v if k in ('qid','side') else int(v) for k,v in x.items()}
            check(tuple(key(x).values())==tag,'keys')
            validate(x)
            rows.append(x)
    check(len(set().union(*map(set,ids.values())))==200 and len(rows)==40000,'paired')
    check([sum(x[k] for x in rows) for k in ('S0_n','S0_correct','S0_W')]==[413661,30802,3667956927],
          'anchors')
    check(sum(x['S0_n']==4 for x in rows)==23143 and sum(x['S0_n']==32 for x in rows)==5594,'stops')
    return rows


def summary(rows,m):
    n = len(rows)
    def column(k):
        return [x[m+'_'+k] for x in rows]
    ts = sorted(column('T'))
    out = dict(method=m,rows=n)
    for k in 'T W n issued finished cancelled peak bursts events idle correct certified'.split():
        v = sum(column(k))
        out[k] = v
        out['mean_'+k] = F(v,n)
    out['max_peak'] = max(column('peak'))
    for p in [50,90,95,99]:
        out['p'+str(p)] = ts[(p*n+99)//100-1]
    out['zero_time'] = ts.count(0)
    return out


def transition(rows,a,b,whole):
    gain = [x[a+'_T']-x[b+'_T'] for x in rows]
    earlier = [x[a+b+'_early'] for x in rows]
    start = sum(x[a+'_T'] for x in rows)
    total = sum(gain)
    v = ratio(100*total,start)
    return dict(edge=a+b,rows=len(rows),before=start,after=start-total,gain=total,
                percent=v,percent_display=show(v),factor=ratio(start,start-total),share=ratio(total,whole),
                positive=sum(j>0 for j in gain),equal=gain.count(0),negative=sum(j<0 for j in gain),
                max_gain=max(gain),early_slots=sum(earlier),early_rows=sum(k>0 for k in earlier),
                equal_slots=sum(x['S0_n'] for x in rows)-sum(earlier)-sum(x[a+b+'_late'] for x in rows),
                later_slots=sum(x[a+b+'_late'] for x in rows),advance=sum(x[a+b+'_advance'] for x in rows),
                max_row_advance=max(x[a+b+'_advance'] for x in rows),
                work_change=sum(x[b+'_W']-x[a+'_W'] for x in rows),
                same_work=sum(x[b+'_W']==x[a+'_W'] for x in rows))


def rate(p,g):
    return ratio(100*(p-g),p)


def stratum(kind,value,rs):
    rec = dict(group=kind,value=value,rows=len(rs))
    for m in MODES:
        for k in ('T','W'):
            rec[m+'_'+k] = sum(r[m+'_'+k] for r in rs)
    p,g = rec['P_T'],rec['G_T']
    dif = [x['PG_gain'] for x in rs]
    r = rate(p,g)
    rec.update(gain=p-g,R=r,R_display=show(r),positive=sum(i>0 for i in dif),
               zero=dif.count(0),negative=sum(i<0 for i in dif))
    return rec


def build(root):
    rows = readrows(root)
    out = defaultdict(list)
    out['summary'] = [summary(rows,m) for m in MODES]
    whole = sum(x['S0_T']-x['Q_T'] for x in rows)
    out['transitions'] = [transition(rows,a,b,whole) for a,b in EDGES]
    check(sum(x['gain'] for x in out['transitions'])==whole,'telescope')
    def bucket(n):
        return next(name for lo,hi,name in [(4,4,'4'),(5,8,'5-8'),(9,16,'9-16'),(17,31,'17-31'),(32,32,'32')]
                    if lo<=n<=hi)
    groups = defaultdict(list)
    cases = defaultdict(list)
    signatures = defaultdict(list)
    for x in rows:
        for k,v in [('all','all'),('fold',x['fold']),('side',x['side']),('block',x['seed']//25),
                    ('qid',x['qid']),('n',bucket(x['S0_n']))]:
            groups[k,v].append(x)
        h,l,e,t = [int(x[k]>0) for k in ('holes','local','PG_early','PG_gain')]
        signatures[h,l,e,t].append(x)
        for case,cond in [('no_gap',not h),('gap_no_release',h and not l),('release_no_gain',l and not t),
                          ('gain',t),('Q_extra_no_gain',x['extra'] and not x['GQ_gain']),
                          ('Q_gain_cost',x['GQ_gain'] and x['extra_work']),('release_without_advance',l and not e),
                          ('advance_without_release',e and not l),('advance_no_gain',e and not t),
                          ('gain_no_advance',t and not e),('release_no_gap',l and not h)]:
            dest = cases[case]
            if cond:
                dest.append(x)
    for name in ('4','5-8','9-16','17-31','32'):
        groups['n',name]
    for (kind,val),rs in sorted(groups.items()):
        rec = stratum(kind,val,rs)
        if kind=='qid':
            check(len(rs)==200,'per question')
            out['question_pairs'].append(dict(qid=val,fold=rs[0]['fold'],**rec))
        else:
            out['strata'].append(rec)
    allrow = next(x for x in out['strata'] if x['group']=='all')
    p,g = allrow['P_T'],allrow['G_T']
    qs = out['question_pairs']
    qs.sort(key=lambda x:(-x['gain'],x['qid']))
    check(len(qs)==200 and sum(F(q['P_T'],200) for q in qs)/200==F(p,40000)
          and sum(F(q['G_T'],200) for q in qs)/200==F(g,40000),'equal weighting')
    for rank,q in enumerate(qs,1):
        q.update(rank=rank,share=ratio(q['gain'],p-g))
        a,b = p-q['P_T'],g-q['G_T']
        r = rate(a,b)
        out['leave_one_out'].append(dict(excluded=q['qid'],questions=199,rows=39800,
                                         P_T=a,G_T=b,gain=a-b,R=r,R_display=show(r)))
    for sig in product((0,1),repeat=4):
        data = signatures[sig]
        rec = dict(zip(['gap','release','advance','gain'],sig))
        rec['rows'] = len(data)
        for k in ('holes','local','PG_early','PG_advance','PG_gain'):
            rec[k] = sum(x[k] for x in data)
        out['mechanism'].append(rec)
    qstats = {k:sum(x[k] for x in rows) for k in ['extra','wasted','Q_cancelled','waste_work','cancel_work',
                                                   'extra_work','GQ_gain','same_time_Q','Q_same_work']}
    for k in ('extra','wasted','Q_cancelled','extra_work','GQ_gain'):
        qstats[k+'_rows'] = sum(x[k]>0 for x in rows)
    out['speculation'] = [qstats]
    for case,rs in cases.items():
        field = 'GQ_gain' if case.startswith('Q_') else 'PG_gain'
        for how in ('first','largest'):
            ex = rs[0] if rs and how=='first' else max(rs,key=lambda x:x[field]) if rs else None
            cols = 'qid fold seed side S0_n P_T G_T Q_T holes local PG_early PG_advance PG_gain GQ_gain extra extra_work'.split()
            out['examples'].append(dict(case=case,selection=how,count=len(rs),
                                        **{k:ex[k] if ex else 'NA' for k in cols}))
    rates = [x['R'] for x in out['leave_one_out']]
    supported = 'NA' not in rates
    low = min(rates) if supported else 'NA'
    def positive(k):
        return sum(x['gain']>0 and x['P_T']>0 for x in out['strata'] if x['group']==k)
    pos = sum(q['gain']>0 for q in qs)
    criteria = dict(main=bool(p and 20*(p-g)>=p),folds=positive('fold')==5,sides=positive('side')==2,
                    questions=pos>=40,deletion=supported and low>=4)
    a = sum(x['P_T'] for x in qs[:5])
    b = sum(x['G_T'] for x in qs[:5])
    out['decision'] = [dict(P_T=p,G_T=g,gain=p-g,R=rate(p,g),R_display=show(rate(p,g)),factor=ratio(p,g),
         folds_positive=positive('fold'),sides_positive=positive('side'),questions_positive=pos,
         loo_min=low,loo_max=max(rates) if supported else 'NA',loo_positive=sum(x!='NA' and x>0 for x in rates),
         top5_share=ratio(a-b,p-g),rest195_R=rate(p-a,g-b),**criteria,passed=all(criteria.values()),
         failures='|'.join(k for k,v in criteria.items() if not v) or 'none')]
    return out


if __name__=='__main__':
    tables = build(R)
    for k,rows in tables.items():
        check(encoded(rows)==(R/(k+'.csv')).read_bytes(),'reconstruction',k)
    print('Public match',len(tables),tables['decision'])
