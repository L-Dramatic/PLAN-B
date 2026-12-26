"""Exact aggregations. A rule is a probability of choosing the second answer."""
from fractions import Fraction as F
from collections import Counter
import io,csv

RULES = 'LEURCMSG'
CONTROL = 'LEURSGM'
CELLS = ['E1L1','E1L2','E2L1','E2L2']
MODES = ['main','noloop','tight']
CATS = ['00','01','10','11']
NA = 'NA'


def csv_bytes(rows):
    f = io.StringIO(newline='')
    w = csv.DictWriter(f,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


def avg(t):
    t = list(t)
    return F(100*sum(t),len(t)) if t else NA


def mass(r,k):
    return 2*r[k+'2']+r[k+'T']


def p(r,k):
    return F(mass(r,k),2*r['n'])


def n(groups):
    return sum(t['n'] for t in groups.values())


def support(g):
    return g['01']['n']>0 and g['10']['n']>0


def balanced(g,k):
    return (1-p(g['10'],k)+p(g['01'],k))/2


def strongest(b):
    v = max(b[k] for k in CONTROL)
    return v,''.join(k for k in CONTROL if b[k]==v)


def decision(size,counts,b,g,drops,valid=True):
    if not valid:
        return 'blocked'
    if size<256 or min(counts)<32:
        return 'support'
    if b>=55 and g>=3 and min(drops)>0:
        return 'signal'
    return 'stop'


def balance(label,keys,groups,table):
    scores = {}
    for k in RULES:
        e = avg(1-p(groups[q]['10'],k) for q in keys)
        l = avg(p(groups[q]['01'],k) for q in keys)
        b = (e+l)/2 if keys else NA
        scores[k] = b
        table.append(dict(scope=label,rule=k,n=len(keys),early_correct=e,late_correct=l,B=b))
    r = dict(scope=label,n=len(keys))
    if keys:
        assert all(scores[k]==50 for k in 'LEU')
        best,methods = strongest(scores)
        return dict(**r,BC=scores['C'],control=methods,best=best,G=scores['C']-best,
                    C_R=scores['C']-scores['R'],M_R=scores['M']-scores['R'],C_M=scores['C']-scores['M'])
    return dict(**r,BC=NA,control=NA,best=NA,G=NA,C_R=NA,M_R=NA,C_M=NA)


def value(g,k):
    d = 2*n(g)
    fix = F(2*g['10']['n']-mass(g['10'],k),d)
    harm = F(2*g['01']['n']-mass(g['01'],k),d)
    late = F(sum(mass(v,k) for v in g.values()),d)
    v = F(g['11']['n']+g['01']['n'],n(g))+fix-harm
    quota = F(g['11']['n']+(1-late)*g['10']['n']+late*g['01']['n'],n(g))
    return v,late,fix,harm,quota


def natural(mode,groups,out):
    valid = [g for g in groups.values() if n(g)]
    vals = {}
    for k in RULES:
        data = [value(g,k) for g in valid]
        v,l,f,h,quota = [avg(r[i] for r in data) for i in range(5)]
        vals[k] = v
        if valid:
            assert v-vals['L']==f-h
        out.append(dict(mode=mode,rule=k,n=len(valid),pairs=sum(map(n,valid)),V=v,late=l,
                 switch=100-l if valid else NA,fix=f,harm=h,net=f-h if valid else NA,
                 quota=quota if k in 'CRM' else NA,ordering=v-quota if valid and k in 'CRM' else NA))
    gain,loss = [avg(F(sum(r[key] for r in g.values()),2*n(g)) for g in valid) for key in ['better','worse']]
    if valid:
        assert gain-loss==vals['C']-vals['R']
    return dict(mode=mode,n=len(valid),C_R_plus=gain,C_R_minus=loss,C_R=vals['C']-vals['R'] if valid else NA,
                C_L=vals['C']-vals['L'] if valid else NA,beat_both=int(vals['C']>max(vals['L'],vals['R'])) if valid else NA)


def compute(data,info):
    keys = sorted(data)
    cells = {r['qid']:r['cell'] for r in info}
    main = {q:data[q][0]['main'] for q in keys}
    common = [q for q in keys if support(main[q])]
    grid = {c:[q for q in common if cells[q]==c] for c in CELLS}
    within = {q:data[q][1] for q in keys}
    inter = [q for q in common if all(r['discord'] for r in within[q])]
    bal,sums,nat,change = [],[],[],[]
    scopes = {'main':common,**grid,**{'omit_'+c:[q for q in common if cells[q]!=c] for c in CELLS},'common_within':inter}
    for tag,subset in scopes.items():
        sums.append(balance(tag,subset,main,bal))
    for mode in MODES:
        groups = {q:data[q][0][mode] for q in keys}
        change.append(natural(mode,groups,nat))
        if mode!='main':
            subset = [q for q in common if support(groups[q])]
            sums.append(balance(mode,subset,groups,bal))
            sums.append(balance('original_'+mode,subset,main,bal))
    cuts = [s['G'] for s in sums if s['scope'].startswith('omit_')]
    first = sums[0]
    result = decision(len(common),list(map(len,grid.values())),first['BC'],first['G'],cuts)
    decision_row = dict(Qstar=change[0]['n'],Qpm=len(common),smallest=min(map(len,grid.values())),
        B_C=first['BC'],G=first['G'],control=first['control'],min_drop=NA if NA in cuts else min(cuts),
        C_L=change[0]['C_L'],C_R=change[0]['C_R'],beat_both=change[0]['beat_both'],verdict=result)
    classes,ties,inside = [],[],[]
    for label,subset in [('all',keys),('common',common)]:
        for c in CATS:
            rows = [main[q][c] for q in subset if main[q][c]['n']]
            for k in 'RCM':
                rate = avg(p(r,k) for r in rows)
                classes.append(dict(scope=label,cat=c,rule=k,n=len(rows),pairs=sum(r['n'] for r in rows),
                    late=rate,J=rate-50 if rate!=NA and c=='11' else NA))
    for j,side in enumerate('EL'):
        for scope,subset in [('all',keys),('common_within',inter)]:
            rows = [within[q][j] for q in subset if within[q][j]['discord']]
            for k in 'RCS':
                inside.append(dict(scope=scope,side=side,rule=k,n=len(rows),pairs=sum(r['discord'] for r in rows),
                    win=avg(F(2*r[k+'W']+r[k+'T'],2*r['discord']) for r in rows),
                    tie=avg(F(r[k+'T'],r['discord']) for r in rows)))
    for branch in ('cross','E','L'):
        for k in RULES if branch=='cross' else 'RCS':
            if branch=='cross':
                counts = [(n(g),sum(r[k+'T'] for r in g.values())) for g in main.values() if n(g)]
            else:
                side = [v['EL'.index(branch)] for v in within.values()]
                counts = [(r['all_pairs'],r[k+'allT']) for r in side if r['all_pairs']]
            ties.append(dict(branch=branch,rule=k,n=len(counts),pairs=sum(d for d,t in counts),
                tied=sum(t for d,t in counts),tie_pct=avg(F(t,d) for d,t in counts)))
    losses,details = [],[]
    if common:
        for k in first['control']:
            delta = {q:100*(balanced(main[q],'C')-balanced(main[q],k)) for q in common}
            for tag,subset in [('all',common),*grid.items()]:
                low = min((delta[q] for q in subset),default=NA)
                losses.append(dict(scope=tag,control=k,n=len(subset),positive=sum(delta[q]>0 for q in subset),
                    zero=sum(delta[q]==0 for q in subset),negative=sum(delta[q]<0 for q in subset),minimum=low,
                    examples=sum(delta[q]==low for q in subset),qid=next((q for q in subset if delta[q]==low),NA)))
            details.extend(dict(qid=q,cell=cells[q],control=k,delta=delta[q]) for q in common)
    flow = [dict(reason=k,n=sum(r['reason']==k for r in info)) for k in ('empty_side','same','length','included')]
    flow.extend([dict(reason='both_directions',n=len(common)),dict(reason='common_within',n=len(inter))])
    out = dict(decision=[decision_row],balance=bal,summary=sums,natural=nat,changes=change,classes=classes,
               within=inside,ties=ties,flow=flow)
    if details:
        out.update(losses=losses,examples=details)
    return out
