"""Exact paired statistics from compressed within-question event counts."""
from collections import Counter
from fractions import Fraction as F
from math import sqrt
from primary import CELLS,group,choose
from store import check

METHODS = ['I','C','L','T','TA','TB','T0']
DIFF = ['T-'+x for x in METHODS if x!='T']+['C-I','L-I']
DROP = ('cd1858','1bd0c2','308569')


def moments(h):
    n = h.total()
    total = sum(x*c for x,c in h.items())
    pos = sum(x*c for x,c in h.items() if x>0)
    up = sum(c for x,c in h.items() if x>0)
    dn = sum(c for x,c in h.items() if x<0)
    squares = sum(x*x*c for x,c in h.items())
    return (n,total,pos,total-pos,squares,up,dn,n-up-dn)


def paired(parts):
    n,total,pos,neg,squares,up,down,zero = map(sum,zip(*parts))
    t = parts[0][0]
    check(t>1 and all(r[0]==t for r in parts),'equal denominators')
    var = sum((x[4]-F(x[1]**2,t))/(t-1) for x in parts)
    return dict(n=n,total=total,positive=pos,negative=neg,squares=squares,up=up,down=down,zero=zero,
                pp=float(100*F(total,n)),mcse_pp=100*sqrt(var/(len(parts)**2*t)))


def compress(events,policy):
    scores = {x:Counter() for x in METHODS+DIFF}
    groups = {k:Counter() for k in ['00','01','10','11','same_slot']}
    for (s,same,i,c,l),count in events.items():
        z = dict(I=i,C=c,L=l)
        z.update({k:z[x] for k,x in choose(policy,s).items()})
        for k in DIFF:
            x,y = k.split('-')
            z[k] = z[x]-z[y]
        for k,h in scores.items():
            h[z[k]] += count
        groups[s][c-i] += count
        if same:
            groups['same_slot'][c-i] += count
    return {k:moments(h) for k,h in scores.items()},groups


def evaluate(totals,n):
    best = max(totals[k] for k in 'ICL')
    leaders = ''.join(k for k in 'ICL' if totals[k]==best)
    g = F(100*(totals['T']-best),n)
    check(g==min(F(100*(totals['T']-totals[k]),n) for k in 'ICL'),'G identity')
    return dict(best=leaders,G=g,G_pp=float(g),strict=int(g>0))


def bounds(i,c,l,t,d,n):
    values = {}
    for k,levels in CELLS.items():
        grouped = [sum(x for s,x in d.items() if group(s)[k]==cell) for cell in levels]
        values[k] = i+sum(max(0,x) for x in grouped)
    v = values['T']
    h = F(100*(v-max(i,c,l)),n)
    gap = F(100*(v-t),n)
    check(v>=max(values.values()) and values['T0']==max(i,c) and gap>=0 and
          h-gap==F(100*(t-max(i,c,l)),n),'upper ordering')
    return dict(**{'V_'+k:F(x,n) for k,x in values.items()},V_pct=float(100*F(v,n)),
                H=h,H_pp=float(h),IC_space=F(100*(v-max(i,c)),n),gap=gap,gap_pp=float(gap))


def decomposition(states,actions):
    n = sum(h.total() for h in states.values())
    a = sum(h.total() for s,h in states.items() if actions[s]=='C')
    rd = sum(x*k for s,h in states.items() if actions[s]=='C' for x,k in h.items())
    d = sum(x*k for h in states.values() for x,k in h.items())
    return a,F(100,n)*(rd-F(a*d,n))


def distribution(values):
    v = sorted(values)
    n = len(v)
    return dict(total=sum(v),mean=float(F(sum(v),n)),minimum=v[0],p50=v[(n-1)//2],
                p90=v[(9*n-1)//10],maximum=v[-1])


def summarize(out,tag,qs,events,policy,flags):
    overall = {}
    mixed = {k:[] for k in ('T','TA','TB')}
    by_state = {k:[] for k in CELLS['T']+['same_slot']}
    for q in qs:
        allrows = sum((events[q,b] for b in range(1,5)),Counter())
        stats,groups = compress(allrows,policy)
        overall[q] = stats
        for s,h in groups.items():
            by_state[s].append(h)
        diag = dict(**tag,qid=q,Qstar=flags[q][0],full_pool=flags[q][1])
        for s in CELLS['T']:
            diag['n_'+s] = groups[s].total()
            diag['D_'+s] = moments(groups[s])[1]
        for k in METHODS+DIFF:
            diag[k] = stats[k][1]
        for k in mixed:
            a,w = decomposition({s:groups[s] for s in CELLS['T']},
                                {s:choose(policy,s)[k] for s in CELLS['T']})
            mixed[k].append((a,w))
            diag[k+'_actions_C'] = a
            diag['W_'+k] = w
        diag['T0_actions_C'] = 2000*int(policy['T0']['all']['action']=='C')
        out['diagnostics'].append(diag)
        for k in DIFF:
            out['question_pairs'].append(dict(**tag,qid=q,pair=k,**paired([stats[k]])))
    for s,hs in by_state.items():
        n,total,pos,neg,sq,up,dn,z = moments(sum(hs,Counter()))
        out['states'].append(dict(**tag,state=s,n=n,questions=sum(bool(h) for h in hs),net=total,
                                  positive=pos,negative=neg,up=up,down=dn,zero=z,
                                  T_action=choose(policy,s)['T'] if s!='same_slot' else 'NA',
                                  T_minus_I=sum((c-i)*count for (state,same,i,c,l),count in
                                      sum(events.values(),Counter()).items()
                                      if (same if s=='same_slot' else s==state) and choose(policy,state)['T']=='C')))

    def subset(name,selected,stats):
        n = sum(stats[q]['I'][0] for q in selected)
        values = {k:sum(stats[q][k][1] for q in selected) for k in METHODS}
        return dict(**tag,subset=name,Q=len(selected),n=n,**values,
                    **(evaluate(values,n) if n else dict(best='NA',G='NA',G_pp='NA',strict='NA')))

    full = subset('all',qs,overall)
    for k in METHODS+DIFF:
        row = paired([overall[q][k] for q in qs])
        if k not in DIFF:
            row['mcse_pp'] = 'NA'
        out['summary'].append(dict(**tag,metric=k,**row))
    d = {s:moments(sum(by_state[s],Counter()))[1] for s in CELLS['T']}
    ceiling = bounds(*(full[k] for k in 'ICLT'),d,full['n'])
    out['policies'].append(dict(**tag,scope='hindsight_only',**ceiling))
    full.update(T_minus_TA=full['T']-full['TA'],T_minus_TB=full['T']-full['TB'])
    for k,rows in mixed.items():
        full[k+'_C'] = sum(a for a,w in rows)
        full['mixed_'+k] = sum(0<a<2000 for a,w in rows)
        full['W_'+k] = sum(w for a,w in rows)/30
        full['W_'+k+'_pp'] = float(full['W_'+k])
    full['question_oracle'] = F(sum(max(s['I'][1],s['C'][1]) for s in overall.values())-
                                max(full['I'],full['C']),600)
    out['actual'].append(full)
    if tag['rule']=='U':
        for q in qs:
            out['leave_one_out'].append(subset(q,[x for x in qs if x!=q],overall))
        for b in range(1,5):
            partial = {q:compress(events[q,b],policy)[0] for q in qs}
            out['blocks'].append(subset(b,qs,partial))
            for k in DIFF:
                out['block_pairs'].append(dict(**tag,block=b,pair=k,**paired([partial[q][k] for q in qs])))
    if tag['dataset']=='BRUMO':
        rest = [q for q in qs if not q.startswith(DROP)]
        check(len(rest)==27 and all(sum(q.startswith(x) for q in qs)==1 for x in DROP),'drop')
        for name,selected in [('Qstar',[q for q in qs if flags[q][0]]),('rest27',rest),
                              ('full_pool',[q for q in qs if flags[q][1]])]:
            out['sensitivity'].append(subset(name,selected,overall))
