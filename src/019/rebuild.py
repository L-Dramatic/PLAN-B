"""Public-only offline reconstruction, using integer counts and rational arithmetic."""
from pathlib import Path
import io,csv,json
from collections import Counter
from fractions import Fraction as F
from math import comb

NA = 'NA'
CELLS = ('E1L1','E1L2','E2L1','E2L2')


def serialize(rows):
    stream = io.StringIO(newline='')
    w = csv.DictWriter(stream,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue().encode()


def read_csv(root,k):
    with (root/(k+'.csv')).open(encoding='utf8') as f:
        return [{key:v if v==NA or key in ('qid','cell','reason','large') else int(v)
                 for key,v in r.items()} for r in csv.DictReader(f)]


def ratio(a,b):
    return F(a,b) if b else NA


def mean(items):
    return ratio(sum(items),len(items))


def pct(x,center=0):
    return 100*(x-center) if x!=NA else NA


def count(r,key):
    return sum(r[key+c] for c in 'WDL')


def A(r,key):
    return ratio(2*r[key+'W']+r[key+'D'],2*count(r,key))


def B(r):
    if r['large']=='equal':
        p = F(r['tL'],r['tL']+r['tE'])
    else:
        m,n,a,b,c,t = [r[k] for k in ('m','N','a','b','c','t')]
        assert n==a+b+c and m<n and 1<=t<=m
        # Sum the small side's share in draws with no strictly better candidate.
        small = sum(F(comb(b,m-i)*comb(c,i)*t,t+i) for i in range(min(m,c)+1))/comb(n,m)
        p = small if r['large']=='E' else 1-small
    assert p==F(r['B_num'],r['B_den'])
    return p


def T(r):
    return F(r['tL'],r['tE']+r['tL'])


def random_share(r):
    return F(r['nL'],r['nL']+r['nE'])


def gate(n,cells,j,drop):
    if n<1024 or any(x<128 for x in cells):
        return 'support'
    if j>=5 and all(v>0 for v in drop):
        return 'late'
    if j<=-5 and all(v<0 for v in drop):
        return 'early'
    return 'pause'


def ready(n,e,l):
    return int(n>=1024 and min(e,l)>=512000)


def direction(v):
    return NA if v==NA else 'positive' if v>0 else 'negative' if v<0 else 'zero'


def summary(rows,materials):
    assert len({r['qid'] for r in rows})==len(rows)
    hist = Counter()
    flow = Counter()
    for r in rows:
        e,l = r['nE'],r['nL']
        assert 0<=r['tE']<=e<=16 and 0<=r['tL']<=l<=16 and r['cell'] in CELLS
        assert bool(e+l)==bool(r['tE']+r['tL'])
        assert bool(e*l)==(r['B_den']!=NA)
        if e*l:
            assert r['m']==min(e,l) and r['N']==max(e,l)
            assert r['large']==('equal' if e==l else 'E' if e>l else 'L')
            assert 0<=B(r)<=1
        elif e+l:
            assert T(r)==random_share(r)
        for k in ('same','p0','match','filtered','float'):
            assert all(r[k+c]>=0 for c in 'WDL')
        assert count(r,'same')+count(r,'p0')==(0 if r['conflict'] else r['uniqueE']*r['uniqueL'])
        assert count(r,'filtered')<=count(r,'match')==count(r,'float')<=count(r,'p0')
        assert r['triple']<=r['uncapped']<=int(count(r,'match')>0)
        assert (r['reason']=='included')==bool(count(r,'match'))
        assert 0<=r['reversed']<=r['changed']<=count(r,'match')
        hist[e,l] += 1
        flow[str(int(e>0))+str(int(l>0))] += 1
        flow[r['reason']] += 1
        flow['conflict_any'] += int(r['conflict']>0)
        flow['conflicting_answers'] += r['conflict']
    qp = [r for r in rows if r['nE']+r['nL']]
    q11 = [r for r in rows if r['nE']*r['nL']]
    qm = [r for r in rows if count(r,'match')]
    stats = []
    def stage(label,subset):
        t = mean(list(map(T,subset)))
        a = mean(list(map(random_share,subset)))
        b = mean(list(map(B,subset))) if label!='plus' else NA
        d = pct(t,a)
        stats.append(dict(scope=label,n=len(subset),passes=sum(r['nE']+r['nL'] for r in subset),
            balanced_candidates=NA if label=='plus' else sum(2*r['m'] for r in subset),
            T_pct=pct(t),R_pct=pct(a),D_pp=d,sign=direction(d),B_pct=pct(b),B_pp=pct(b,F(1,2)),
            B_sign=direction(pct(b,F(1,2)))))
        return d
    dp,d11,dm = stage('plus',qp),stage('both',q11),stage('matched',qm)
    if qp:
        assert dp*len(qp)==(d11*len(q11) if q11 else 0)
    paired = []
    def pairs(label,subset,k='match'):
        sel = [r for r in subset if count(r,k)]
        rate = mean([A(r,k) for r in sel])
        effect = pct(rate,F(1,2))
        paired.append(dict(scope=label,n=len(sel),base=len(subset),coverage=ratio(len(sel),len(subset)),
              coverage11=ratio(len(sel),len(q11)),pairs=sum(count(r,k) for r in sel),
              wins=sum(r[k+'W'] for r in sel),ties=sum(r[k+'D'] for r in sel),losses=sum(r[k+'L'] for r in sel),
              late_pct=pct(rate),diff_pp=effect,sign=direction(effect)))
        return effect
    j = pairs('primary',q11)
    pairs('p0_matched',qm,'p0')
    pairs('p0_all',q11,'p0')
    pairs('same',q11,'same')
    pairs('once',qm if not qm else [r for r in qm if not r['repeatE'] and not r['repeatL']])
    paired[-1].update(base=len(qm),coverage=ratio(paired[-1]['n'],len(qm)))
    pairs('no_loop',qm,'filtered')
    pairs('unquantized',qm,'float')
    cells,drop = [],[]
    for c in CELLS:
        g = [r for r in qm if r['cell']==c]
        v = pairs(c,g)
        u = pairs('omit_'+c,[r for r in qm if r['cell']!=c])
        cells.append(dict(cell=c,n=len(g),J=v,remaining=len(qm)-len(g),dropJ=u))
        drop.append(u)
    groups = []
    for lab in ['all','E','equal','L']:
        sel = [r for r in qm if lab=='all' or lab==('E' if r['nE']>r['nL'] else 'equal' if r['nE']==r['nL'] else 'L')]
        dist = Counter(direction(A(r,'match')-F(1,2)) for r in sel)
        groups.append(dict(more=lab,n=len(sel),positive=dist['positive'],zero=dist['zero'],negative=dist['negative'],
                           J=pct(mean([A(r,'match') for r in sel]),F(1,2))))
    changes = []
    for r in qm:
        v = 100*A(r,'match')-50
        change = ratio(j-v,len(qm)-1)
        changes.append(dict(qid=r['qid'],effect_pp=v,delta_deleted=change,after=NA if change==NA else j+change))
    biggest = max((abs(r['delta_deleted']) for r in changes if r['delta_deleted']!=NA),default=NA)
    extremes = []
    for direction_name,target in [('early',min),('late',max)]:
        best = target((r['effect_pp'] for r in changes),default=NA)
        examples = [r for r in changes if r['effect_pp']==best and (best>0 if direction_name=='late' else best<0)]
        extremes.append(dict(direction=direction_name,n=len(examples),extreme_pp=best if examples else NA,
                example=examples[0]['qid'] if examples else NA))
    risks = []
    for event in ('nonEOS','cap','loop'):
        for method in ('top','all'):
            frac = [F(r[method+'_'+event],r['tE']+r['tL'] if method=='top' else r['nE']+r['nL']) for r in qp]
            risks.append(dict(flag=event,method=method,questions=len(frac),pct=pct(mean(frac))))
    ties = [dict(plus=len(qp),top_tied=sum(r['tL']+r['tE']>1 for r in qp),
        both_top=sum(r['tL']*r['tE']>0 for r in qp),
        raw_both_top=sum(r['rawL']*r['rawE']>0 for r in qp),
        raw_share_changed=sum(F(r['rawL'],r['rawE']+r['rawL'])!=T(r) for r in qp),
        changed_pairs=sum(r['changed'] for r in qm),reversed_pairs=sum(r['reversed'] for r in qm),
        affected_q=sum(r['changed']>0 for r in qm))]
    assert [r['cell'] for r in materials]==list(CELLS)
    for m in materials:
        assert m['N3']==sum(r['triple'] for r in qm if r['cell']==m['cell'])
    n,e,l,a = [sum(v[k] for v in materials) for k in ['N3','SE','SL','SA']]
    u = sum(r['uncapped'] for r in qm)
    decision = dict(plus=len(qp),both=len(q11),matched=len(qm),D_pp=dp,D11_pp=d11,B11_pp=stats[1]['B_pp'],
                 J=j,D_sign=direction(dp),J_sign=direction(j),min_cell=min(c['n'] for c in cells),
                 max_abs_change=biggest,extreme_count=NA if biggest==NA else sum(abs(r['delta_deleted'])==biggest for r in changes),
                 verdict=gate(len(qm),[v['n'] for v in cells],j,drop),N3=n,SE=e,SL=l,SA=a,uncapped=u,
                 cap_ratio=ratio(n,u),arm_gap=ratio(e-l,a+l),ready=ready(n,e,l))
    tables = dict(decision=[decision],rates=stats,paired=paired,cells=cells,groups=groups,risks=risks,
           ties=ties,extremes=extremes,counts=[dict(nE=i,nL=k,questions=hist[i,k]) for i in range(17) for k in range(17)],
           attrition=[dict(stage=k,n=flow[k]) for k in ('00','10','01','11','not11','conflict','incomplete','identical',
                                           'length','included','conflict_any','conflicting_answers')])
    if changes:
        tables['influence'] = changes
    return tables


def rebuild(root):
    if not __debug__:
        raise RuntimeError('assertions required')
    cfg = json.loads((root/'inputs.json').read_bytes())
    if cfg['status']=='blocked':
        assert cfg['reason'] and len(cfg['files'])==128
        assert not (root/'ledger.csv').exists()
        assert (root/'decision.csv').read_bytes()==serialize([dict(verdict='blocked',D=NA,B=NA,J=NA,N3=NA,ready=NA)])
        print('Blocked receipt verified. No empirical results.')
        return
    rows = read_csv(root,'ledger')
    out = summary(rows,read_csv(root,'materials'))
    for k,v in out.items():
        assert (root/(k+'.csv')).read_bytes()==serialize(v),k
    print('Public exact match',len(out),'tables',len(rows),'questions',out['decision'][0]['verdict'])


if __name__=='__main__':
    rebuild(Path('reports/019'))
