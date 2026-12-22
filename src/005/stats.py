"""Main exact accounting using within-question integer units."""
from fractions import Fraction as F
from math import lcm
from collections import Counter
from store import check

PAIRS = 'L-R L-P L-I R-I P-I R-P'.split()


def summarize(records):
    scale = lcm(*(max(1,row[m+'_top']) for pair in records for row in pair for m in 'IPRL'))
    totals = {}
    cells = Counter()
    for rule in 'UF':
        vectors = {}
        for j,name in enumerate(['WR','NR']):
            data = {}
            for m in 'IPRL':
                data[m] = [r[j][m+'_F']*scale if rule=='F' else
                           r[j][m+'_in']*scale//max(1,r[j][m+'_top']) for r in records]
            for k in PAIRS:
                data[k] = [a-b for a,b in zip(data[k[0]],data[k[2]])]
            for i,t in enumerate(records):
                v = {k:x[i] for k,x in data.items()}
                check(v['L-I']==v['P-I']+v['R-P']+v['L-R'] and
                      v['L-P']==v['R-P']+v['L-R'],'sums')
                if rule=='U':
                    r = t[j]
                    status = ''.join('W' if v[m]==scale else 'T' if v[m] else 'Z' for m in 'PRL')
                    cells[name+'/status/'+status] += 1
                    cells[name+'/coverage/'+str(r['P_O'])+str(r['R_O'])] += 1
                    for x in 'RI':
                        n1,n2 = r['L_nvotes'],r[x+'_nvotes']
                        key = 'empty'
                        if n1 and n2:
                            g1,g2 = r['L_cg'],r[x+'_cg']
                            w1,w2 = [0 if r[m+'_wrong']=='NA' else r[m+'_wrong'] for m in ('L',x)]
                            a = g1*n2-g2*n1
                            b = w2*n1-w1*n2
                            check(a+b==(g1-w1)*n2-(g2-w2)*n1,'margin')
                            key = ''.join('+' if u>0 else '-' if u<0 else '0' for u in (a,b))
                        cells[name+'/margin'+x+'/'+key] += 1
            vectors[name] = data
        delta = {k:[n-w for w,n in zip(vectors['WR'][k],vectors['NR'][k])] for k in data}
        vectors['delta'] = delta
        for x in 'RI':
            check(all(a==b-c for a,b,c in zip(delta['L-'+x],delta['L'],delta[x])),'difference in differences')
        for reg,block in vectors.items():
            for k,col in block.items():
                totals['/'.join([reg,rule,k])] = [str(F(sum(col),scale)),
                    str(F(sum(max(0,x) for x in col),scale)),str(F(sum(x*x for x in col),scale**2)),
                    sum(x>0 for x in col),sum(x<0 for x in col),
                    *[str(F(sum(col[i:i+500]),scale)) for i in range(0,2000,500)]]
    return dict(totals=totals,cells=dict(cells))


def classify(values):
    return 1 if min(values)>0 else -1 if max(values)<0 else 0


def judge(stats,subset):
    result = {}
    for k in PAIRS:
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
