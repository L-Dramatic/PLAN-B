"""Hard 030 restoration gate and 031 release tables. No private identifiers."""
import csv
from itertools import combinations_with_replacement
from pathlib import Path
import primary as p
import audit
from fractions import Fraction as F
from collections import Counter

def old_table(k):
    with Path('reports/030',k+'.csv').open(encoding='utf8') as src:
        return list(csv.DictReader(src))

def restore030(groups,qs):
    assert len(groups)==len(qs)==160 and sum(map(len,groups))==1777
    diag={(x['group'],x['arm'],x['metric']):F(x['value']) for x in old_table('diagnostics')}
    baseline=p.compare(qs,groups,'CA')
    audit.check_comparison(groups,baseline)
    d=[q['mean']['C']-q['mean']['A'] for q in qs]
    gain=sum(x for x in d if x>0)
    loss=-sum(x for x in d if x<0)
    baseline.update(gain=gain,loss=loss,U=100*gain/160,H=100*loss/160)
    ref=next(x for x in old_table('summary') if x['left']=='C' and x['right']=='A')
    for k in ref:
        if k in ('left','right','check_error'):
            continue
        if k in ('low','high','se'):
            assert abs(baseline[k]-float(ref[k]))<=1e-8
        else:
            assert baseline[k]==F(ref[k]),k
    for k in 'AGC':
        assert all(e['margins'][k]!=0 for g in groups for e in g)
        assert p.avg([q['mean'][k] for q in qs])==diag['arm',k,'mean']
    assert (baseline['up'],baseline['down'],baseline['flat'])==(66,69,25)
    names=['loss','tie','win']
    for i,r in enumerate(names):
        for j,l in enumerate(names):
            assert baseline[f'n{i}{j}']==diag['transition',r,l]
    assert [baseline[k] for k in ['n02','n20','n22','n00']]==[347,320,688,422]
    for length in ['shorter','longer','same']:
        sub=[q['layers'][length] for q in qs if length in q['layers']]
        assert len(sub)==diag['length',length,'questions']
        assert sum(e['length']==length for g in groups for e in g)==diag['length',length,'edges']
        for k in 'AC':
            assert p.avg([x[k] for x in sub])==diag['length',length,k]
    modes=Counter()
    both=Counter()
    for g,x in zip(groups,d):
        plus=any(e['d']>0 for e in g)
        minus=any(e['d']<0 for e in g)
        modes[plus,minus]+=1
        if plus and minus:
            both[audit.sign(x)]+=1
    assert [modes[i,j] for i,j in [(1,0),(0,1),(1,1),(0,0)]]==[40,40,68,12]
    assert [both[i] for i in (1,-1,0)]==[26,29,13]
    prev=old_table('decision')[0]
    trigger=1 if not int(prev['execution_ok']) else 2 if baseline['U']<2 else 3 if (
        baseline['delta']<2 or baseline['low']<=0) else 4 if (
        not int(prev['lead']) or not int(prev['wording_pass'])) else 5
    assert trigger==int(prev['first'])==3
    return dict(previous_first=trigger,only_gain=40,only_loss=40,both=68,neither=12,
                both_up=26,both_down=29,both_flat=13,exact_sums=True,nine_cells=True,length_restored=True)

def decompose(qs,groups):
    n=len(qs)
    moves=[]
    moments=[]
    for j in p.DIR:
        cells={}
        for z,d in [('+',1),('-',-1)]:
            key=j+z
            cnt=sum(q['cells'][key] for q in qs)
            pp=sum(F(100*q['cells'][key],n*q['m']) for q in qs)
            weights=[F(100,n*len(g)) for g in groups for e in g if e['d']==d and e['move']==j]
            assert len(weights)==cnt and sum(weights)==pp
            cells['correct' if d>0 else 'damage']=(cnt,pp)
        pos,gain=cells['correct']
        neg,loss=cells['damage']
        assert gain-loss==p.avg([q['net'][j] for q in qs])
        moves.append(dict(direction=j,correct=pos,damage=neg,correct_pp=gain,damage_pp=loss,net_pp=gain-loss))
    assert sum(x['correct']+x['damage'] for x in moves)==667
    assert sum(x['correct']-x['damage'] for x in moves)==27
    assert sum(x['net_pp'] for x in moves)==p.avg([100*(q['mean']['C']-q['mean']['A']) for q in qs])
    assert sum((1-i*2)*(row['correct_pp']+row['damage_pp']) for i,row in enumerate(moves[:2]))==p.avg(
        [q['short_change'] for q in qs])
    for j,k in combinations_with_replacement(p.DIR,2):
        xy=sum(q['net'][j]*q['net'][k] for q in qs)
        def col(g,r):
            return F(100,len(g))*sum(e['d'] for e in g if e['move']==r)
        assert xy==sum(col(g,j)*col(g,k) for g in groups)
        moments.append(dict(x=j,y=k,N=n,sum_x=sum(q['net'][j] for q in qs),
                            sum_y=sum(q['net'][k] for q in qs),sum_xy=xy))
    return moves,moments

def assemble(qs,groups,independent):
    results=[p.compare(qs,groups,k) for k in p.PAIRS]
    errors=[audit.check_comparison(independent,r) for r in results]
    moves,moments=decompose(qs,independent)
    n,values=p.matched(qs)
    assert n>=117
    audit.check_matched(independent,n,values)
    matched=[dict(arm=k,N=n,shorter=v[0],longer=v[1],equal_accuracy=v[2],choose_long=v[3]) for k,v in values.items()]
    rest=moves[1]['net_pp']+moves[2]['net_pp']
    cd,cb=results[:2]
    decision=dict(previous_first=3,unchanged=sum(e['d']==0 for g in groups for e in g),
        short_shift_pp=p.avg([q['short_change'] for q in qs]),LT_pp=rest,LT_positive=int(rest>0),
        CD_positive=int(cd['delta']>0),CB_positive=int(cb['delta']>0),
        CD_contains_zero=int(cd['low']<=0<=cd['high']),
        matched_CD_same_sign=int(audit.sign(values['CD'][2])==audit.sign(cd['delta'])),
        matched_CB_same_sign=int(audit.sign(values['CB'][2])==audit.sign(cb['delta'])),stop=31)
    arms={k:dict(mean=p.avg([q['mean'][k] for q in qs]),ties=sum(e['credit'][k]==F(1,2) for g in groups for e in g))
          for k in p.ARMS}
    return dict(summary=results,moves=moves,moments=moments,matched=matched,decision=[decision]),arms,max(errors)
