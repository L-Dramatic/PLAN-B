"""Selection is source-only. Apply choices only after committing both directions."""
from fractions import Fraction as F
from collections import Counter
from integral import Q,select
import alternate,domain

DIRECTIONS = [('H','A'),('A','H')]


def show(v):
    return format(v,'.9f')


def choose(group,params):
    totals = list(map(sum,zip(*(v[0] for v in group.values()),strict=True)))
    lock = {'all':select(totals,params)}
    for q,(x,_) in sorted(group.items()):
        lock[q] = select([v-m for v,m in zip(totals,x,strict=True)],params)
    return lock


def choices(data):
    params = domain.universe()[2]
    return {s:choose(data[s],params) for s in ['H','A']}


def selection_table(selected):
    params = domain.universe()[2]
    return [dict(source=s,omit=q,B=i,w0=params[i][0],P=j,w_plus=params[j][0],bonus=params[j][1])
            for s in 'HA' for q,(i,j) in selected[s].items()]


def source_table(data):
    _,grid,params,_ = domain.universe()
    out = []
    for s in 'HA':
        group = data[s]
        for i,(w,b) in enumerate(params):
            total = sum(x[0][i] for x in group.values())
            acc = F(total,Q*len(group))
            out.append(dict(source=s,sid=i,w=w,b=b,linear=int(not b),mass840=total,
                            accuracy=acc,pct=show(100*acc)))
    return out


def row(source,target,omit,data,locked):
    _,grid,params,_ = domain.universe()
    x,y = locked[source].get(omit,locked[source]['all'])
    j,k = locked[target].get(omit,locked[target]['all'])
    m = grid[params[y][0],0]
    g = [pair for q,pair in data[target].items() if q!=omit]
    def total(i,clean=False):
        return sum(pair[int(clean)][i] for pair in g)
    def pp(v):
        return F(100*v,len(g)*Q)
    v,u = total(x),total(y)
    space = pp(total(k)-total(j))
    weight,bonus = pp(total(m)-v),pp(u-total(m))
    gap = pp(u-v)
    assert space>=0 and weight+bonus==gap
    if not params[y][1]:
        assert gap==0 and x==y
    clean = pp(total(y,True)-total(x,True))
    strict = pp(u-total(j))
    record = dict(source=source,target=target,omit=omit,n=len(g),B=x,P=y,weight_only=m,
                  w0=params[x][0],w_plus=params[y][0],b_plus=params[y][1],target_B=j,target_P=k,
                  B_pct=pp(v),P_pct=pp(u),target_B_pct=pp(total(j)),target_P_pct=pp(total(k)),
                  U_target=space,G=gap,clean=clean,weight=weight,bonus=bonus,vs_target_B=strict,
                  G_display=show(gap))
    return record,(space,gap,clean,weight,bonus,strict)


def decision_tables(data,locked,independent):
    _,grid,params,_ = domain.universe()
    alt,gate = alternate.verify(independent,params,locked,grid,Q)
    pairs = []
    deleted = []
    for key in ['all']+sorted(q for group in data.values() for q in group):
        r = [row(s,t,key,data,locked) for s,t in DIRECTIONS]
        assert [x[1] for x in r]==alt[key]
        a,b = [x[0] for x in r]
        g = (a['G']+b['G'])/2
        if key=='all':
            pairs = [a,b]
        else:
            z = 'H' if key in data['H'] else 'A'
            d = dict(qid=key,removed_from=z,G=g,G_display=show(g),sign=(g>0)-(g<0))
            for c,t in zip(('HA','AH'),(a,b)):
                for k in ('n','B','P','G','clean','weight','bonus','vs_target_B'):
                    d[c+'_'+k] = t[k]
            deleted.append(d)
    def mean(k):
        return sum(t[k] for t in pairs)/2
    def by_target(s):
        return next(r['U_target'] for r in pairs if r['target']==s)
    target = mean('U_target')
    gain = mean('G')
    lo = min(z['G'] for z in deleted)
    hi = max(z['G'] for z in deleted)
    clean = mean('clean')
    ok = gain>=F(1,4) and all(v['G']>0 for v in pairs) and lo>0 and clean>0
    code = 0 if target<F(1,2) else 2 if ok else 1
    assert code==gate and len(deleted)==60
    d = dict(U_H=by_target('H'),U_A=by_target('A'),U=target,G_HA=pairs[0]['G'],G_AH=pairs[1]['G'],
             G=gain,G_clean=clean,weight=mean('weight'),bonus=mean('bonus'),vs_target_B=mean('vs_target_B'),
             loo_min=lo,loo_max=hi,worst='|'.join(x['qid'] for x in deleted if x['G']==lo),
             positive=sum(x['sign']==1 for x in deleted),negative=sum(x['sign']==-1 for x in deleted),
             zero=sum(x['sign']==0 for x in deleted),space_ok=target>=F(1,2),gain_ok=gain>=F(1,4),
             both_positive=all(v['G']>0 for v in pairs),loo_ok=lo>0,clean_ok=clean>0,
             verdict=['stop_space','stop_transfer','discuss'][code],U_display=show(target),G_display=show(gain))
    return dict(decision=[d],transfer=pairs,leave_one_out=deleted,selection=selection_table(locked),
                source_scores=source_table(data))


def contributions(data,transfer):
    questions,summary = [],[]
    for r in transfer:
        s,t,i,j,m = [r[k] for k in ['source','target','B','P','weight_only']]
        delta = {}
        for q,(a,b) in sorted(data[t].items()):
            gap = F(100*(a[j]-a[i]),Q)
            delta[q] = gap/60
            questions.append(dict(source=s,target=t,qid=q,B840=a[i],mid840=a[m],P840=a[j],
                B_clean840=b[i],P_clean840=b[j],weight=F(100*(a[m]-a[i]),Q),bonus=F(100*(a[j]-a[m]),Q),
                G_row=gap,G_contribution=gap/60,clean_contribution=F(100*(b[j]-b[i]),60*Q)))
        assert 2*sum(delta.values())==r['G']
        summary.append((s+t,delta))
    summary.append(('both',{**summary[0][1],**summary[1][1]}))
    focus = []
    for name,d in summary:
        pos = sorted((k for k,v in d.items() if v>0),key=lambda k:(-d[k],k))
        top = pos[:2]
        low = min(d,key=lambda k:(d[k],k))
        focus.append(dict(direction=name,positive=len(pos),negative=sum(v<0 for v in d.values()),
                    zero=sum(v==0 for v in d.values()),top='|'.join(top) or 'NA',
                    top_sum=sum(d[k] for k in top),rest=sum(v for k,v in d.items() if k not in top),
                    bottom=low,bottom_value=d[low]))
    return dict(by_question=questions,concentration=focus)
