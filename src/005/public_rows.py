"""Anonymous-only checks and question diagnostics; never imports private code."""
from collections import Counter
from fractions import Fraction as Q
from itertools import product
from math import lcm
from pathlib import Path
import csv

REG = ['WR','NR']
PAIRS = ['L-R','L-P','L-I','R-I','P-I','R-P']
METHODS = list('IPRL')
ALL = METHODS+PAIRS


def expect(v):
    if not v:
        raise ValueError('public invariant failed')


def sign(x):
    return int(x>0)-int(x<0)


def bound(r):
    # Only fields available before seeing R.
    g = r['L_cg']-r['P_cg']
    if not g:
        return Q(),Q()
    s = r['G_n']-g
    d = r['L_distinct']-r['L_O']
    p = r['P_distinct']-r['P_O']
    a,b = (r[m+'_wrong'] if r[m+'_wtie'] else 0 for m in 'LP')
    max_wrong = min(s-max(0,d-p-1),a)
    floor = Q(1,1+min(d,s//g)) if g==max_wrong else Q(int(g>max_wrong))
    cap = max(0,s-d*(g-1),r['L_wtie'] if g==a-b else 0)
    return floor,Q(int(a-b<=g and s<=d*g),cap+1)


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
    expect(low==r['lo'] and high==r['hi'] and low<=r['R_U']<=high)
    for m in METHODS:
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


def load(root,model,part,ids,pools):
    rows = {q:{r:[] for r in REG} for q in ids}
    for name in REG:
        for b in range(1,5):
            file = root/'repeat'/f'{model}-{name}-b{b}-p{part}.csv'
            with file.open(encoding='utf8') as f:
                for raw in csv.DictReader(f):
                    q = raw.pop('qid')
                    expect(raw.pop('model')==model and raw.pop('regime')==name)
                    row = {k:(v if v in ['NA','budget','exhausted'] else Q(v) if
                              k in ('lo','hi') or k.endswith('_U') else int(v)) for k,v in raw.items()}
                    expect(row['block']==b==(row['trial']-1)//500+1)
                    validate(row,pools[q],name=='NR')
                    rows[q][name].append(row)
    for group in rows.values():
        for batch in group.values():
            expect([r['trial'] for r in batch]==list(range(1,2001)))
    return rows


def hist(seq,scale):
    return Counter({Q(k,scale):v for k,v in Counter(seq).items()})


def arrays(batch):
    scale = lcm(*(max(1,r[m+'_top']) for name in REG for r in batch[name] for m in METHODS))
    data = {}
    for rule in 'UF':
        for name in REG:
            rows = batch[name]
            v = {m:[int(r[m+'_'+rule]*scale) for r in rows] for m in METHODS}
            for k in PAIRS:
                v[k] = [a-b for a,b in zip(v[k[0]],v[k[2]])]
            for j,val in enumerate(v['L-I']):
                expect(val==v['L-P'][j]+v['P-I'][j]==v['P-I'][j]+v['R-P'][j]+v['L-R'][j])
            data[name,rule] = v
        delta = {k:[y-x for x,y in zip(data['WR',rule][k],data['NR',rule][k])] for k in ALL}
        for key in ('L-R','L-I'):
            expect(all(x==y-z for x,y,z in zip(delta[key],delta['L'],delta[key[2]])))
        data['delta',rule] = delta
    return scale,data


def groups(rows):
    out = {}
    for name,keys in [('coverage',['00','01','10','11']),
                      ('status',[''.join(v) for v in product('WTZ',repeat=3)]),
                      ('ties',['00','01','10','11']),('marginR',[]),('marginI',[])]:
        if not keys:
            keys = [''.join(v) for v in product('-0+',repeat=2)]+['empty']
        for key in keys:
            out[name,key] = []
    for j,r in enumerate(rows):
        status = ''.join('Z' if not r[m+'_in'] else 'T' if r[m+'_top']>1 else 'W' for m in 'PRL')
        out['status',status].append(j)
        out['coverage',str(r['P_O'])+str(r['R_O'])].append(j)
        out['ties',''.join(str(int(r[m+'_top']>1)) for m in 'RL')].append(j)
        for m in 'RI':
            tag = 'empty'
            if r['G_n'] and r[m+'_nvotes']:
                def part(k,what):
                    return Q(0 if r[k+'_'+what]=='NA' else r[k+'_'+what],r[k+'_nvotes'])
                first = part('L','cg')-part(m,'cg')
                second = part(m,'wrong')-part('L','wrong')
                tag = ''.join({-1:'-',0:'0',1:'+'}[sign(v)] for v in (first,second))
            out['margin'+m,tag].append(j)
    return out


def question(batch):
    scale,values = arrays(batch)
    moments,blocks,strata,fees,bounds,examples = {},{},{},{},{},{}
    for (reg,rule),v in values.items():
        for metric,col in v.items():
            moments[reg,rule,metric] = hist(col,scale)
            if reg!='delta':
                for b in range(4):
                    blocks[reg,rule,metric,b+1] = hist(col[b*500:b*500+500],scale)
    for reg,rows in batch.items():
        for (key,tag),indices in groups(rows).items():
            for metric in (['L-R','L-P'] if key in ['coverage','status'] else
                           ['L-I'] if key=='marginI' else ['L-R']):
                for rule in ('UF' if key=='coverage' else 'U'):
                    strata[reg,key,tag,metric,rule] = hist((values[reg,rule][metric][i] for i in indices),scale)
        fees[reg] = d = Counter(n=len(rows))
        for r in rows:
            for k,v in r.items():
                if k.endswith(('_flip','_set','_remain','_empty','_unique','_parent','_child','_cost',
                               '_n','_exact_exhausted','_O','_distinct')):
                    d[k] += v
            for k in 'IG':
                d[k+'_exhausted'] += int(r[k+'_stop']=='exhausted')
                d[k+'_repeat'] += int(r[k+'_unique']<r[k+'_n'])
            for m in METHODS:
                n = r[m+'_nvotes']
                d[m+'_defined'] += int(n>0)
                if n:
                    d[m+'_gold_sum'] += Q(r[m+'_cg'],n)
                    d[m+'_wrong_sum'] += Q(0 if r[m+'_wrong']=='NA' else r[m+'_wrong'],n)
            for value,label in [('NA','NA'),(0,'disjoint'),(1,'common')]:
                d['overlap_'+label] += int(r['overlap']==value)
        bounds[reg] = dict(n=len(rows),low=sum(r['lo'] for r in rows),high=sum(r['hi'] for r in rows),
                           actual=sum(r['R_U'] for r in rows),above=sum(r['L_U']>r['hi'] for r in rows),
                           below=sum(r['L_U']<r['lo'] for r in rows),
                           violations=sum(not r['lo']<=r['R_U']<=r['hi'] for r in rows))
        for i,x in enumerate(values[reg,'U']['L-R']):
            if x:
                examples.setdefault((reg,sign(x)),rows[i]['trial'])
    return moments,blocks,strata,fees,bounds,examples
