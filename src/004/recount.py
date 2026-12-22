"""Independent statistics from the second implementation. No primary imports."""
from fractions import Fraction as F
from collections import defaultdict


def recompute(rows):
    n = len(rows)
    result = {}
    for rule in ['F','U']:
        columns = defaultdict(list)
        paired = [0,0,0,0]
        ties = [0,0]
        blocks = [0]*4
        for index,r in enumerate(rows):
            m,i,p,l,c,t,e = [F(r[k+'_F']) if rule=='F' else
                             (F(1,r[k+'_top']) if r[k+'_in'] else F()) for k in 'MIPLCTE']
            for key,amount in zip('M I P L C T E I-M P-I L-P L-I C-L L-M C-M C-I T-L E-T C-E D'.split(),
                                  [m,i,p,l,c,t,e,i-m,p-i,l-p,l-i,c-l,l-m,c-m,c-i,t-l,e-t,c-e,2*l-c-i]):
                columns[key].append(amount)
            paired[[3,1,2,0][2*r['I_O']+r['L_O']]] += l-i
            ties[int(r['L_top']>=2)] += c-l
            blocks[index//500] += l-i
        counts = []
        values = []
        # For each I index, sum the L column for the appropriate subset except itself.
        for a,b in [(1,1),(0,1),(1,0),(0,0)]:
            subset = [k for k,row in enumerate(rows) if row['L_O']==b]
            total = sum(columns['L'][k] for k in subset)
            count = score = 0
            for j,row in enumerate(rows):
                if row['I_O']==a:
                    drop = int(row['L_O']==b)
                    size = len(subset)-drop
                    count += size
                    score += total-drop*columns['L'][j]-size*columns['I'][j]
            counts.append(F(count,n*(n-1)))
            values.append(F(score,n*(n-1)))
        metrics = {k:[sum(v),sum(u for u in v if u>0),sum(u**2 for u in v)]
                   for k,v in columns.items()}
        result[rule] = dict(metrics=metrics,cross=values[:3]+counts,paired=paired,ties=ties,blocks=blocks)
    return result


def decision(records):
    def total(rule,k,exclude=-1):
        return sum(r[rule]['metrics'][k][0] for j,r in enumerate(records) if j!=exclude)
    votes = [total('F','L-I'),total('U','L-M')]
    votes.extend(map(sum,zip(*(r['U']['blocks'] for r in records))))
    good = True
    bigger = total('F','D')>0
    for leave in range(-1,len(records)):
        part = [v['U'] for idx,v in enumerate(records) if idx!=leave]
        votes.append(total('U','L-I',leave))
        bigger &= total('U','D',leave)>0
        good &= all(sum(r[k][0] for r in part)>0 for k in ['paired','cross'])
    verdict = int(all(x>0 for x in votes))-int(all(x<0 for x in votes))
    return [verdict,int(good and verdict==1),int(bigger)]
