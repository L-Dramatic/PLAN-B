"""Public-key join and anonymous reconstruction. No private data or execution driver."""
from pathlib import Path
from fractions import Fraction as Q
from collections import Counter,defaultdict
from math import lcm
from itertools import chain
import csv
from derivative import compute,marked,coefficients

PAIRS = 'C-Z C-E Z-E E-L Z-L C-L C-I Z-I'.split()
REG = ['WR','NR']
DIMS = ['L_tie','common','same','small']
EDGES = ['LE','EZ','ZC','LC']
KINDS = 'empty keep gain loss wrong break enter both'.split()
D = Path('reports/006')


def expect(ok):
    if not ok:
        raise ValueError('public invariant')


def sign(x):
    return (x>0)-(x<0)


def bound(old):
    n,g,h,a,b,w,k = [int(old[x]) if old[x]!='NA' else 0 for x in
                     'G_n P_cg R_cg P_wrong R_wrong L_wrong L_wtie'.split()]
    if not n or not w:
        return (Q(bool(n)),)*2
    s = n*(g+h)+6*g*h
    u = w-b
    z = sorted((u,w//2,a))[1]
    values = [n*w+6*i*(w-i) for i in [z,u,a]]
    return tuple(Q(int(s>=v),k+1 if s==v else 1) for v in (max(values),min(values)))


def verify(row,old):
    low,high = bound(old)
    expect((low,high)==(Q(row['lo']),Q(row['hi'])))
    bins = [tuple(map(int,u.split(':'))) for u in row['hist'].split('|')]
    expect(bins==sorted(bins) and len({v[:3] for v in bins})==len(bins))
    triples = [v[:3] for v in bins for _ in range(v[3])]
    p,r,d = zip(*triples)
    n,m = sum(p),sum(d)
    expect(n==sum(r)==int(row['n'])==int(old['G_n']) and m==int(row['m'])==int(old['agree']))
    expect(all(0<=c<=min(a,b) and a+b>0 for a,b,c in triples))
    h,N = compute(p,r,m)
    expect(h>0 and sum(N)==h*m and len(p)==int(row['candidates'])==int(old['L_distinct']))
    grades = [(a+b,n*(a+b)+6*a*b,h*(a+b)+6*u,a+b+6*c) for (a,b,c),u in zip(triples,N)]
    gold = tuple(int(old[x]) for x in ('P_cg','R_cg','dg'))
    expect(gold in triples or gold==(0,0,0))
    for j,k in enumerate('LEZC'):
        high_score = max(g[j] for g in grades)
        top = [t for t,g in zip(triples,grades) if g[j]==high_score]
        expect(len(top)==int(row[k+'_top']) and int(gold in top)==int(row[k+'_in']))
    for k in 'LEZCI':
        u = Q(int(row[k+'_in']),int(row[k+'_top']))
        expect(u.numerator==int(row[k+'_num']) and u.denominator==int(row[k+'_den']))
        expect(0<=int(row[k+'_F'])<=int(row[k+'_in']) and (int(row[k+'_top'])>1 or int(row[k+'_F'])==u))
        if k in 'LCI':
            expect(u==Q(old[k+'_U']) and all(row[k+'_'+s]==old[k+'_'+s] for s in ['top','in','F']))
        if k=='E':
            expect(low<=u<=high)
    common = max(p)+max(r)==max(a+b for a,b,c in triples)
    expect(common==bool(int(row['common'])) and (common and old['P_top']==old['R_top']=='1')==bool(int(row['same'])))
    expect(row['L_tie']==old['L_tie'] and (len(p)<=2)==bool(int(row['small'])))
    for e in EDGES:
        a,b = e
        ta,tb = [int(row[k+'_top']) for k in e]
        flip = int(row[e+'_flip'])
        if ta==tb==1:
            expect(flip==int(row[e+'_set']))
            kind = 'keep' if not flip else ('gain' if row[b+'_F']=='1' else 'loss' if row[a+'_F']=='1' else 'wrong')
        else:
            kind = 'both' if min(ta,tb)>1 else 'enter' if tb>1 else 'break'
        expect(kind==row[e+'_kind'] and (flip or row[a+'_F']==row[b+'_F']))
        if not int(row[e+'_set']):
            expect(ta==tb and row[a+'_in']==row[b+'_in'] and not flip)
    expect(row['LC_set']==old['LC_set'] and row['LC_flip']==old['LC_flip'])
    for lane in 'IG':
        for k in ['n','unique','cost','parent','child','remain','stop','exact_exhausted']:
            expect(row[lane+'_'+k]==old[lane+'_'+k])
        expect(int(row[lane+'_cost'])+int(row[lane+'_remain'])==250000)
    return {k:(v if k.endswith(('_kind','_stop')) else Q(v) if k in ('lo','hi') else int(v))
            for k,v in row.items() if k not in ('dataset','model','regime','qid','hist')}


def load(root,model,part,ids):
    out = {q:{k:[] for k in REG} for q in ids}
    for reg in REG:
        for b in range(1,5):
            name = f'{model}-{reg}-b{b}-p{part}'
            def rows(path):
                with path.open(encoding='utf8') as f:
                    yield from csv.DictReader(f)
            batch = chain(*(rows(root/'repeat'/(name+'-'+s+'.csv')) for s in 'ab'))
            for x,y in zip(batch,rows(D/'repeat'/(name+'.csv')),strict=True):
                expect(all(x[k]==y[k] for k in 'dataset model regime qid trial block'.split()))
                expect(x['dataset']=='BRUMO' and x['model']==model and x['regime']==reg
                       and b==int(x['block'])==1+(int(x['trial'])-1)//500)
                out[x['qid']][reg].append(verify(x,y))
        for q in ids:
            expect([r['trial'] for r in out[q][reg]]==list(range(1,2001)))
        marked.cache_clear()
        coefficients.cache_clear()
    return out


def question(batch):
    moments,blocks,strata,fees,bounds,examples,changes = {},{},{},{},{},{},{}
    for reg,rows in batch.items():
        scale = lcm(*(r[m+'_den'] for r in rows for m in 'LEZCI'))
        def hist(values):
            return Counter({Q(x,scale):n for x,n in Counter(values).items()})
        groups = {(k,v):[i for i,x in enumerate(rows) if x[k]==v] for k in DIMS for v in range(2)}
        for rule in 'UF':
            data = {m:[x[m+'_F']*scale if rule=='F' else x[m+'_num']*scale//x[m+'_den'] for x in rows]
                    for m in 'LEZCI'}
            for pair in PAIRS:
                data[pair] = [a-b for a,b in zip(data[pair[0]],data[pair[2]])]
            expect(all(a==b+c+d for a,b,c,d in zip(*(data[k] for k in ['C-L','C-Z','Z-E','E-L']))))
            for k,col in data.items():
                moments[reg,rule,k] = hist(col)
                for i in range(4):
                    blocks[reg,rule,k,i+1] = hist(col[i*500:i*500+500])
                if k in PAIRS:
                    for (dim,tag),indices in groups.items():
                        strata[reg,dim,tag,k,rule] = hist(col[i] for i in indices)
            if rule=='U':
                for e in EDGES:
                    col = data[e[1]+'-'+e[0]]
                    for dim,tag,indices in [('all',0,range(2000))]+[(k,v,idx) for (k,v),idx in groups.items()]:
                        c = Counter(n=len(indices),sets=sum(rows[i][e+'_set'] for i in indices),
                                    flips=sum(rows[i][e+'_flip'] for i in indices))
                        c.update({k:0 for k in KINDS})
                        c.update(rows[i][e+'_kind'] for i in indices)
                        changes[reg,dim,tag,e] = (c,hist(col[i] for i in indices))
                for kind in KINDS:
                    times = [r['trial'] for r in rows if r['ZC_kind']==kind]
                    examples[reg,kind] = (len(times),min(times) if times else None)
                bounds[reg] = dict(n=len(rows),unresolved=sum(r['lo']!=r['hi'] for r in rows),
                    low=Q(sum(data['C']),scale)-sum(r['hi'] for r in rows),
                    high=Q(sum(data['C']),scale)-sum(r['lo'] for r in rows),
                    actual=Q(sum(data['C-E']),scale),common=sum(r['common'] for r in rows),
                    common_CL=Q(sum(x for x,r in zip(data['C-L'],rows) if r['common']),scale),
                    same_unique=sum(r['same'] and r['C_top']==1 for r in rows),
                    gain=sum(r['same'] and r['LC_kind']=='gain' for r in rows),
                    loss=sum(r['same'] and r['LC_kind']=='loss' for r in rows))
        fees[reg] = c = Counter(rows=len(rows),candidates=sum(r['candidates'] for r in rows),
                                max_n=max(r['n'] for r in rows),agree=sum(r['m'] for r in rows))
        for lane in 'IG':
            for k in ('n','unique','cost','remain','parent','child','exact_exhausted'):
                c[lane+'_'+k] = sum(r[lane+'_'+k] for r in rows)
            c[lane+'_exhausted'] = sum(r[lane+'_stop']=='exhausted' for r in rows)
            c[lane+'_repeat'] = sum(r[lane+'_n']>r[lane+'_unique'] for r in rows)
    return moments,blocks,strata,fees,bounds,examples,changes
