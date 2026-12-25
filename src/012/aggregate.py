"""Analytic budget intersections and grouped primary checkpoints."""
from fractions import Fraction as F
from collections import Counter,defaultdict
from store import *
from curves import vertices,worst,dot

NAMES = ('G','F','Q','GF','GQ','FQ')


def mix(row):
    cost = row['R_X']
    values = {}
    for name in NAMES:
        i,j = name[0],name[-1]
        a,b = row[i+'_X'],row[j+'_X']
        if len(name)==1:
            if a>cost:
                continue
            p = F(0)
        elif min(a,b)<cost<max(a,b):
            p = F(cost-a,b-a)
        else:
            continue
        weights = [F(1-p if k==i else p if k==j else 0) for k in 'GFQ']
        z = (1-p)*row[i+'_Z']+p*row[j+'_Z']
        x = (1-p)*a+p*b
        assert x<=cost
        values[name] = [*weights,z,x,cost-x]
    best = min(values,key=lambda k:values[k][3])
    simple = min((k for k in values if 'F' not in k),key=lambda k:values[k][3])
    base = row['G_Z']
    j = (values[best][3]-row['R_Z'])/base if base else 'NA'
    a = F(base-row['R_Z'],base) if base else 'NA'
    return dict(points=values,best=best,simple=simple,J=j,A=a)


def required(x,minval):
    return x!='NA' and x>=minval


def gates(stats):
    return [required(stats['all']['J'],F(1,100)),required(stats['all']['A'],F(2,100)),
            *[stats[k]['J']!='NA' and stats[k]['J']>0 for k in ['A','B']],
            all(x['J']!='NA' and x['J']>0 for k,x in stats.items() if k.startswith('omit'))]


def tally(c):
    acc = defaultdict(Counter)
    ids = set()
    distribution = defaultdict(list)
    for b,name in blocks(c):
        for row in records(P/'repeat'/(name+'.csv')):
            q = row['qid']
            ids.add(q)
            n = int(row['n'])
            bucket = next(label for hi,label in [(4,'4'),(8,'5-8'),(16,'9-16'),(31,'17-31'),(32,'32')] if n<=hi)
            values = {'rows':1,'W':int(row['W']),'n':n}
            for m in 'GFRQ':
                for k in 'W X V Z T30 issued finished cancelled unused tau1 tau2 tau3 tau4 simultaneous'.split():
                    v = int(row[m+'_'+k])
                    values[m+'_'+k] = v
                    if k in ('W','X','V','Z','T30'):
                        distribution[m+'_'+k].append(v)
                if m in 'FR':
                    for k in 'S promoted pauses resumes'.split():
                        values[m+'_'+k] = int(row[m+'_'+k])
            for label in ('all',q,row['side'],'n'+bucket,'ERR'+str(int(int(row['ERR'])>0))):
                acc[label].update(values)
    assert len(ids)==30 and acc['all']['rows']==6000
    mixes = {label:mix(acc[label]) for label in ['all','A','B']}
    for q in ids:
        assert acc[q]['rows']==200
        omitted = {k:v-acc[q][k] for k,v in acc['all'].items()}
        mixes['omit'+q] = mix(omitted)
    quant = {}
    for k,vs in distribution.items():
        vs.sort()
        quant[k] = [vs[(p*len(vs)-1)//100] for p in (50,95,99)]
    total = acc['all']
    profile = {m:[total[m+'_tau'+i] for i in '1234'] for m in 'GFRQ'}
    r = F(5,2)
    least = worst(profile['G'],profile['R'],r)
    envelope = {' '.join(map(str,v)):[dot(profile[m],v) for m in 'GFRQ'] for v in vertices(r)}
    return dict(acc=acc,mixes=mixes,gate=gates(mixes),quant=quant,envelope=envelope,least=least)


if __name__=='__main__':
    guard('verify')
    cells = {c:tally(c) for c in CELLS}
    passes = all(cells['H4']['gate'])
    follow = passes and cells['H4']['least'][0]>0 and all(cells[c]['mixes']['all']['J']>0 for c in ['H1','A4'])
    save(P/'stats.json',dict(cells=cells,primary=passes,follow=follow))
    seal('aggregate',[P/'stats.json'])
    print('Statistics sealed',now())
