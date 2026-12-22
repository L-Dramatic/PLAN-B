"""Anonymous-only checks and question diagnostics; never imports private code."""
from collections import Counter
from fractions import Fraction as Q
from itertools import product
from math import lcm
from pathlib import Path
import csv

REG = ['WR','NR']
OLD = 'X-R X-L X-I J-R J-L J-I J-X L-J L-R'.split()
NEW = 'X-R J-R J-X L-J L-R X-L X-I X-C L-I R-I C-I'.split()
DECOMP = 'X-R J-X L-J L-R'.split()


def expect(v):
    if not v:
        raise ValueError('public invariant failed')


def sign(x):
    return int(x>0)-int(x<0)


def bound(r):
    if not r['R_in']:
        return Q(),Q()
    rt = r['R_top']
    if rt==1 or r['L_in'] and r['L_top']==1:
        return Q(1),Q(1)
    hit = r['overlap']==1
    base = Q(1,rt) if not r['P_cg'] else Q(1)
    if not r['L_in']:
        return Q(),Q() if hit else base
    if hit and r['P_cg']:
        return Q(1,1+min(r['R_wtie'],r['L_wtie'])),Q(1,2)
    return base,base


def validate(r,pool,nr):
    for lane in 'IG':
        get = lambda x:r[lane+'_'+x]
        expect(get('cost')==get('parent')+get('child')==250000-get('remain')<=250000)
        expect(0<=get('unique')<=min(pool['W'],get('n')) and get('empty')==(get('n')==0))
        full = bool(nr and pool[lane+'_exhaust'])
        expect(get('stop')==('exhausted' if full else 'budget'))
        expect(get('exact_exhausted')==(full and get('remain')==0))
        if nr:
            expect(get('n')==get('unique') and (get('n')==pool['W'])==full)
            if full:
                expect(get('cost')==pool['A' if lane=='I' else 'H'])
    expect(r['G_n']<=r['I_n'] and r['P_cg']+r['R_cg']==r['L_cg'])
    low,high = bound(r)
    expect((low,high)==(r['X_lo'],r['X_hi']) and low<=r['X_U']<=high)
    rt,lt,h = r['R_top'],r['L_top'],r['intersection']
    expect(r['X_top']==r['peak_n']<=rt and (not h or h==r['X_top']))
    expect(r['X_in']==int(r['R_in'] and r['P_cg']==r['P_peak']))
    expect(r['R_max']==max(r['R_cg'],0 if r['R_wrong']=='NA' else r['R_wrong']))
    expect(r['layer']==(0 if not rt else 1 if rt==1 else 2 if r['R_max']==1 else 3))
    expect(r['case']==(0 if not rt else (3 if not h else 1 if lt==1 else 2) if rt==1
                       else 4 if not h else 6 if h==lt else 5))
    expect(r['rescue']==int(rt>1 and r['X_in']>r['L_in']) and
           r['loss']==int(rt>1 and r['X_in']<r['L_in']) and r['shrink']==int(rt>r['X_top']))
    for k in 'XJ'+('C' if 'C_top' in r else ''):
        expect(r[k+'_U']==Q(r[k+'_in'],r[k+'_top'] or 1) and r[k+'_F']<=r[k+'_in'])
    for key in ['_U','_F','_in','_top']:
        expect(r['J'+key]==r[('R' if rt==1 else 'L')+key] and (rt!=1 or r['X'+key]==r['R'+key]))
    for m in 'IPRL':
        v = lambda x:r[m+'_'+x]
        expect(v('nvotes')==(r['I_n'] if m=='I' else (2 if m=='L' else 1)*r['G_n']))
        expect(v('O')==(v('cg')>0) and v('distinct')>=v('top') and v('wtie')<=v('distinct')-v('O'))
        expect((v('wrong')=='NA')==(v('wtie')==0)==(v('distinct')==v('O')))
        w = 0 if v('wrong')=='NA' else v('wrong')
        expect(v('in')==int(v('cg')>=w and v('O')) and v('top')==v('in')+v('wtie')*int(w>=v('cg')))
        expect(v('U')==Q(v('in'),v('top') or 1) and 0<=v('F')<=v('in')
               and (v('top')>1 or v('U')==v('F')))
    expect(r['P_U']!=1 or r['R_U']!=1 or r['L_U']==1)
    expect((r['overlap']=='NA')==(r['L_wtie']==0 or r['R_wtie']==0))


def load(root,model,part,ids,pools,old):
    from contextlib import ExitStack
    rows = {q:{r:[] for r in REG} for q in ids}
    for name in REG:
        for b in range(1,5):
            file = f'{model}-{name}-b{b}-p{part}.csv'
            with ExitStack() as files:
                def reader(path):
                    return csv.DictReader(files.enter_context(path.open(encoding='utf8')))
                data = reader(root/('archive_check' if old else 'repeat')/file)
                if old:
                    left = reader(Path('reports/005/repeat')/file)
                    data = zip(left,data,strict=True)
                for item in data:
                    if old:
                        orig,raw = item
                        expect(all(orig[k]==raw[k] for k in orig.keys()&raw.keys()))
                        raw = {**orig,**raw}
                    else:
                        raw = item
                    q = raw.pop('qid')
                    expect(raw.pop('model')==model and raw.pop('regime')==name and
                           raw.pop('dataset')==('AIME' if old else 'BRUMO'))
                    row = {k:(v if v in ['NA','budget','exhausted'] else Q(v) if
                              k in ('X_lo','X_hi','lo','hi') or k.endswith('_U') else int(v)) for k,v in raw.items()}
                    expect(row['block']==b==(row['trial']-1)//500+1)
                    validate(row,pools[q],name=='NR')
                    rows[q][name].append(row)
    for group in rows.values():
        for batch in group.values():
            expect([r['trial'] for r in batch]==list(range(1,2001)))
    return rows


def hist(seq,scale):
    return Counter({Q(k,scale):v for k,v in Counter(seq).items()})


def arrays(batch,methods,pairs):
    scale = lcm(*(max(1,r[m+'_top']) for name in REG for r in batch[name] for m in methods))
    data = {}
    for rule in 'UF':
        for name in REG:
            rows = batch[name]
            v = {m:[int(r[m+'_'+rule]*scale) for r in rows] for m in methods}
            for k in pairs:
                v[k] = [a-b for a,b in zip(v[k[0]],v[k[2]])]
            for j,val in enumerate(v['L-R']):
                expect(val==v['J-R'][j]+v['L-J'][j]==v['X-R'][j]+v['J-X'][j]+v['L-J'][j])
            data[name,rule] = v
        delta = {k:[y-x for x,y in zip(data['WR',rule][k],data['NR',rule][k])] for k in methods+pairs}
        for key in pairs:
            expect(all(x==y-z for x,y,z in zip(delta[key],delta[key[0]],delta[key[2]])))
        data['delta',rule] = delta
    return scale,data


def question(batch,old):
    pairs = OLD if old else NEW
    methods = list('IRLJX' if old else 'IPRLJXC')
    scale,values = arrays(batch,methods,pairs)
    moments,blocks,strata,fees,bounds,examples,candidates,uncertain = {},{},{},{},{},{},{},{}
    for (reg,rule),v in values.items():
        for metric,col in v.items():
            moments[reg,rule,metric] = hist(col,scale)
            if reg!='delta':
                for b in range(4):
                    blocks[reg,rule,metric,b+1] = hist(col[b*500:b*500+500],scale)
    for reg,rows in batch.items():
        for key,n in [('layer',4),('case',7)]:
            for tag in range(n):
                indices = [i for i,r in enumerate(rows) if r[key]==tag]
                for metric in DECOMP:
                    for rule in 'UF':
                        strata[reg,key,tag,metric,rule] = hist((values[reg,rule][metric][i] for i in indices),scale)
                candidates[reg,key,tag] = c = Counter(n=len(indices))
                for col in 'R_in L_in X_in rescue loss shrink XR_flip XL_flip XJ_flip RL_flip XL_set XR_set'.split():
                    c[col] = sum(rows[i][col] for i in indices)
                for pair in ('XL','XJ','RL','XR'):
                    c[pair+'_order'] = sum(rows[i][pair+'_flip'] and not rows[i][pair+'_set'] for i in indices)
        fees[reg] = d = Counter(n=len(rows))
        uncertain[reg] = Counter()
        for r in rows:
            for k,v in r.items():
                if k.endswith(('_remain','_empty','_unique','_parent','_child','_cost','_n','_exact_exhausted',
                               '_O','_distinct')) or k in ('agree','dg'):
                    d[k] += v
            for k in 'IG':
                d[k+'_exhausted'] += int(r[k+'_stop']=='exhausted')
                d[k+'_repeat'] += int(r[k+'_unique']<r[k+'_n'])
            for k in 'PR':
                d[k+'_errors'] += r[k+'_distinct']-r[k+'_O']
            for k in ('rescue','loss'):
                if r[k]:
                    examples.setdefault((reg,k),r['trial'])
            for pair in ('XL','XJ','RL','XR'):
                if r[pair+'_flip'] and not r[pair+'_set']:
                    examples.setdefault((reg,pair+'_order'),r['trial'])
            if r['X_lo']!=r['X_hi']:
                uncertain[reg][r['X_U']] += 1
                examples.setdefault((reg,'uncertain_'+str(r['X_U'])),r['trial'])
        bounds[reg] = dict(n=len(rows),low=sum(r['X_lo'] for r in rows),high=sum(r['X_hi'] for r in rows),
                           actual=sum(r['X_U'] for r in rows),ties=sum(r['layer']>=2 for r in rows),
                           distinct_ties=sum(r['layer']==2 for r in rows),unresolved=uncertain[reg].total(),
                           R=sum(r['R_U'] for r in rows),L=sum(r['L_U'] for r in rows),
                           violations=sum(not r['X_lo']<=r['X_U']<=r['X_hi'] for r in rows))
        for rule in 'UF':
            for k in pairs:
                for i,x in enumerate(values[reg,rule][k]):
                    if x:
                        examples.setdefault((reg,rule+'_'+k+'_'+str(sign(x))),rows[i]['trial'])
    return moments,blocks,strata,fees,bounds,examples,candidates,uncertain
