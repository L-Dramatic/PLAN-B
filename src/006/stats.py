"""Main exact accounting using within-question integer units."""
from fractions import Fraction as F
from math import lcm
from collections import Counter
from store import check




def summarize(records,methods,pairs):
    scale = lcm(*(max(1,row[m+'_top']) for pair in records for row in pair for m in methods))
    totals = {}
    cells = Counter()
    for rule in 'UF':
        vectors = {}
        for j,name in enumerate(['WR','NR']):
            data = {}
            for m in methods:
                data[m] = [r[j][m+'_F']*scale if rule=='F' else
                           r[j][m+'_in']*scale//max(1,r[j][m+'_top']) for r in records]
            for k in pairs:
                data[k] = [a-b for a,b in zip(data[k[0]],data[k[2]])]
            for i,t in enumerate(records):
                v = {k:x[i] for k,x in data.items()}
                check(v['L-R']==v['J-R']+v['L-J']==v['X-R']+v['J-X']+v['L-J'],'sums')
                if rule=='U':
                    for k in ('layer','case'):
                        cells[name+'/'+k+'/'+str(t[j][k])] += 1
            vectors[name] = data
        delta = {k:[n-w for w,n in zip(vectors['WR'][k],vectors['NR'][k])] for k in data}
        vectors['delta'] = delta
        for k in pairs:
            check(all(a==b-c for a,b,c in zip(delta[k],delta[k[0]],delta[k[2]])),'difference in differences')
        for reg,block in vectors.items():
            for k,col in block.items():
                totals['/'.join([reg,rule,k])] = [str(F(sum(col),scale)),
                    str(F(sum(max(0,x) for x in col),scale)),str(F(sum(x*x for x in col),scale**2)),
                    sum(x>0 for x in col),sum(x<0 for x in col),
                    *[str(F(sum(col[i:i+500]),scale)) for i in range(0,2000,500)]]
    return dict(totals=totals,cells=dict(cells))


def classify(values):
    return 1 if min(values)>0 else -1 if max(values)<0 else 0


def judge(stats,subset,pairs):
    result = {}
    for k in pairs:
        directions,qs = [],[]
        for reg in ('WR','NR'):
            def col(q,rule,index=0):
                return F(stats[q]['totals'][reg+'/'+rule+'/'+k][index])
            full = sum(col(q,'U') for q in stats)
            tests = [full]+[full-col(q,'U') for q in sorted(stats)]
            tests += [sum(col(q,'U',h) for q in stats) for h in range(5,9)]
            tests.append(sum(col(q,'F') for q in stats))
            directions.append(classify(tests))
            qs.extend(sum(col(q,rule) for q in subset) for rule in 'UF')
        result[k] = directions+[classify(directions+qs)]
    return result
