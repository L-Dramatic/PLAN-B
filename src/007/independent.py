"""Secondary statistics and sign decisions from separate exact histograms."""
from fractions import Fraction as Q
from collections import Counter,defaultdict


def independent_stats(records,methods,pairs):
    totals = {}
    cells = defaultdict(int)
    series = defaultdict(list)
    for wr,nr in records:
        for row,name in zip((wr,nr),('WR','NR')):
            for kind in 'small same common L_tie LC_kind ZC_kind EZ_kind LE_kind'.split():
                cells[f'{name}/{kind}/{row[kind]}'] += 1
            v = {}
            for rule in ('U','F'):
                d = {k:Q(row[k+'_num'],row[k+'_den']) if rule=='U' else row[k+'_F'] for k in methods}
                for k in pairs:
                    d[k] = d[k[0]]-d[k[-1]]
                for k,z in d.items():
                    v[rule+'/'+k] = z
            for k,z in v.items():
                series[name+'/'+k].append(z)
    for k,col in series.items():
        c = Counter(col)
        amounts = [sum(x*num for x,num in c.items()),sum(x*num for x,num in c.items() if x>0),
                   sum(x*x*num for x,num in c.items())]
        totals[k] = [*map(str,amounts),sum(num for x,num in c.items() if x>0),
                     sum(num for x,num in c.items() if x<0),
                     *[str(sum(col[j*500:(j+1)*500])) for j in range(4)]]
    return dict(totals=totals,cells=dict(cells))


def verdict(records,star,pairs,exclude):
    out = {}
    for pair in pairs:
        sides = []
        signs = set()
        retained = []
        for reg in ['WR','NR']:
            columns = {rule:{key:[Q(value['totals']['/'.join([reg,rule,pair])][i]) for i in (0,5,6,7,8)]
                           for key,value in records.items()} for rule in ['U','F']}
            tests = list(map(sum,zip(*columns['U'].values())))
            tests.extend(sum(v[0] for q,v in columns['U'].items() if q!=drop) for drop in records)
            tests.append(sum(v[0] for v in columns['F'].values()))
            sides.append(int(all(x>0 for x in tests))-int(all(x<0 for x in tests)))
            for c in columns.values():
                z = sum(v[0] for q,v in c.items() if q in star)
                retained.append(sum(v[0] for q,v in c.items() if q not in exclude))
                signs.add((z>0)-(z<0))
        signs.update(sides)
        out[pair] = sides+[sides[0] if len(signs)==1 else 0,int(min(retained)>0)]
    return out
