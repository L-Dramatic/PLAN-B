"""Private reduction. Select each table action on each row and sum its integers."""
from collections import defaultdict,Counter
from fractions import Fraction as F
from curves import vertices
from mix import LIB,SETS,solve,route
from store import *


def reduce(c):
    totals = defaultdict(Counter)
    names = LIB+['R','D_R']
    for _,name in blocks(c):
        old = records(LAST/'repeat'/(name+'.csv'))
        for x,y in zip(records(P/'repeat'/(name+'.csv')),old,strict=True):
            a = {**y,**x}
            assert all(x[k]==y[k] for k in ('cell','qid','seed','side','n','W'))
            d = int(x['d'])
            physical = {}
            for m in ['G','F','R','Q',*NEW]:
                values = [int(a[m+'_'+k]) for k in ('X','Z','tau1','tau2','tau3','tau4')]
                physical[m] = values+[int(values[0]*20>int(a['W']))]
            # Reuse a computed vector for repeated aliases, never simulate a mapping.
            for i in names:
                v = physical[route(i,d)]
                for group in ['all',x['qid'],x['side']]:
                    groupkey = (group,i)
                    if groupkey not in totals:
                        totals[groupkey] = [0]*7
                    item = totals[groupkey]
                    for j in range(7):
                        item[j] += v[j]
    def values(group):
        if group.startswith('omit'):
            return {i:[x-y for x,y in zip(totals['all',i],totals[group[4:],i])] for i in names}
        return {i:totals[group,i] for i in names}
    qs = sorted({g for g,i in totals if len(g)==16})
    assert len(qs)==30
    mixes = {}
    for group in ['all','A','B']+['omit'+q for q in qs]:
        v = values(group)
        pairs = {k:t[:2] for k,t in v.items()}
        out = {}
        for lev in ('B0','B1','B2','B3')+ (('hard',) if group=='all' else ()):
            result = solve(SETS[lev],pairs,v['R'][0])
            result['J'] = (result['Z']-v['R'][1])/v['G'][1] if v['G'][1] else 'NA'
            result['risk'] = sum(result[w]*v[result[i]][6] for i,w in [('i','p'),('j','q')] if result[w])
            out[lev] = result
        assert all(out['B'+str(k)]['Z']>=out['B'+str(k+1)]['Z'] for k in range(3))
        mixes[group] = out
    v = values('all')
    old = next(x for x in records(LAST/'decision.csv') if x['cell']==c)
    assert str(mixes['all']['B0']['J'])==old['J']
    assert str(F(v['G'][1]-v['R'][1],v['G'][1]))==old['A']
    env = {}
    rates = []
    for vertex in vertices(F(5,2)):
        # integer service in a common unit, exact for every allowed vertex
        from math import lcm
        unit = lcm(*(z.denominator for z in vertex))
        pairs = {k:(a[0],sum(int(t*unit)*u for t,u in zip(vertex,a[2:6]))) for k,a in v.items()}
        point = solve(LIB,pairs,v['R'][0])
        point['Z'] /= unit
        point['J'] = (point['Z']*unit-pairs['R'][1])/pairs['G'][1]
        rates.append(point['J'])
        env[' '.join(map(str,vertex))] = point
    js = [mixes[g]['B3']['J'] for g in mixes if g.startswith('omit')]
    tests = [mixes['all']['B3']['J']>=F(1,100),mixes['A']['B3']['J']>0,mixes['B']['B3']['J']>0,min(js)>0]
    return dict(points=v,mixes=mixes,envelope=env,tests=tests,worst=min(rates),loo=min(js))


if __name__=='__main__':
    guard('verify')
    cells = {c:reduce(c) for c in CELLS}
    main = all(cells['H4']['tests'])
    follow = main and cells['H4']['worst']>0 and all(cells[c]['mixes']['all']['B3']['J']>0 for c in ('A4','H1'))
    save(P/'stats.json',dict(cells=cells,primary=main,follow=follow))
    seal('aggregate',[P/'stats.json'])
    print('Statistics sealed',now())
