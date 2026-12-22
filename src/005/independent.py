"""Secondary statistics and sign decisions from separate exact histograms."""
from fractions import Fraction as Q
from collections import Counter,defaultdict


def independent_stats(records):
    totals = {}
    cells = defaultdict(int)
    series = defaultdict(list)
    for wr,nr in records:
        sides = []
        for row,name in zip((wr,nr),('WR','NR')):
            state = ''.join('Z' if not row[x+'_in'] else 'W' if row[x+'_top']==1 else 'T' for x in 'PRL')
            cells[name+'/status/'+state] += 1
            cells[name+'/coverage/'+''.join(str(int(row[x+'_cg']>0)) for x in 'PR')] += 1
            for m in ['I','R']:
                def ratio(tag,field):
                    v = row[tag+'_'+field]
                    return Q(0 if v=='NA' else v,row[tag+'_nvotes'])
                def sign(x):
                    return '0' if not x else '+' if x>0 else '-'
                label = 'empty'
                if row['L_nvotes'] and row[m+'_nvotes']:
                    label = sign(ratio('L','cg')-ratio(m,'cg'))+sign(ratio(m,'wrong')-ratio('L','wrong'))
                cells[name+'/margin'+m+'/'+label] += 1
            v = {}
            for rule in ('U','F'):
                i,p,r,l = [Q(row[x+'_'+rule]) for x in 'IPRL']
                for k,y in zip('I P L R P-I L-R L-I R-P L-P R-I'.split(),(i,p,l,r,p-i,l-r,l-i,r-p,l-p,r-i)):
                    v[rule+'/'+k] = y
            sides.append(v)
            for k,z in v.items():
                series[name+'/'+k].append(z)
        for k in sides[0]:
            series['delta/'+k].append(sides[1][k]-sides[0][k])
    for k,col in series.items():
        c = Counter(col)
        amounts = [sum(x*num for x,num in c.items()),sum(x*num for x,num in c.items() if x>0),
                   sum(x*x*num for x,num in c.items())]
        totals[k] = [*map(str,amounts),sum(num for x,num in c.items() if x>0),
                     sum(num for x,num in c.items() if x<0),
                     *[str(sum(col[j*500:(j+1)*500])) for j in range(4)]]
    return dict(totals=totals,cells=dict(cells))


def verdict(records,star):
    out = {}
    for pair in ('L-I','L-P','R-I','L-R','P-I','R-P'):
        sides = []
        signs = set()
        for reg in ['WR','NR']:
            columns = {rule:{key:[Q(value['totals']['/'.join([reg,rule,pair])][i]) for i in (0,5,6,7,8)]
                           for key,value in records.items()} for rule in ['U','F']}
            tests = list(map(sum,zip(*columns['U'].values())))
            tests.extend(sum(v[0] for q,v in columns['U'].items() if q!=drop) for drop in records)
            tests.append(sum(v[0] for v in columns['F'].values()))
            sides.append(int(all(x>0 for x in tests))-int(all(x<0 for x in tests)))
            for c in columns.values():
                z = sum(v[0] for q,v in c.items() if q in star)
                signs.add((z>0)-(z<0))
        signs.update(sides)
        out[pair] = sides+[sides[0] if len(signs)==1 else 0]
    return out
