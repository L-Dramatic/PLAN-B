"""Second implementation. Read source columns and rebuild all selected groups.
No calls to the first implementation's feature, comparison or aggregation functions.
"""
from fractions import Fraction as F
from itertools import combinations,product
from collections import Counter,defaultdict
import math,struct
from common import *


def enumerate_b(e,l):
    m = min(len(e),len(l))
    if not m:
        return None
    total = Counter()
    for x in combinations(e,m):
        for y in combinations(l,m):
            best = max(max(x),max(y))
            total[x.count(best),y.count(best)] += 1
    return sum(F(j*v,i+j) for (i,j),v in total.items())/sum(total.values())


def flags2(seq):
    tail = seq[-1]!=151643
    body = seq if tail else seq[:-1]
    repeated = len(body)>=128 and body[-128:]==body[-32:]*4
    return (tail,len(seq)==4096,151643 in seq[:-1],seq==[151643],repeated)


def match(groups,prompt):
    records = defaultdict(set)
    keep,passed,comp = [],[],[]
    for g in groups:
        for x,reward,flag in g:
            records[x].add(reward)
        p = [j for j in range(len(g)) if g[j][1]==1]
        passed.append(p)
        valid = [j for j in p if sum(g[j][2][t] for t in (0,2,3))==0]
        comp.append(len(valid))
        seen = {g[j][0]:j for j in reversed(valid)}
        keep.append(sorted(seen.values()))
    bad = sum(len(z)==2 for z in records.values())
    x,y = groups
    found = {k:set() for k in ['same','p0','match','filtered']}
    triples = set()
    unlimited = 0
    if not bad:
        for b,e in product(keep[1],keep[0]):
            left,right = x[e][0],y[b][0]
            if left==right:
                found['same'].add((e,b))
            else:
                found['p0'].add((e,b))
                u,v = len(left)//4,len(right)//4
                if 10*abs(v-u)<=min(u,v):
                    found['match'].add((e,b))
                    if not any((x[e][2][-1],y[b][2][-1])):
                        found['filtered'].add((e,b))
        for a in reversed(keep[1]):
            for i,j in found['match']:
                seqs = (x[i][0],y[j][0],y[a][0])
                if len(set(seqs))==3:
                    unlimited = 1
                    lengths = [len(s)//4 for s in seqs]
                    if all(t<=2048-prompt for t in lengths):
                        triples.add((abs(lengths[0]-lengths[1]),i,j,a,*lengths))
    return dict(raw=passed,complete=comp,keep=keep,conflict=bad,sets={k:sorted(v) for k,v in found.items()},
                triple=sorted(triples)[0] if triples else None,unrestricted=unlimited,
                flags=[[v[2] for v in g] for g in groups])


def check_result(r,groups,info):
    e,l = [[v[3][0] for v in side if v[1]] for side in groups]
    assert (len(e),len(l))==(r['nE'],r['nL'])
    for i,side in enumerate((e,l)):
        assert sum(all(z>=a for a in e+l) for z in side)==r['t'+'EL'[i]]
    b = enumerate_b(e,l)
    if b is None:
        assert r['B_num']==r['B_den']=='NA'
    else:
        assert b==F(r['B_num'],r['B_den'])
    changes = 0
    for k,slots in info['sets'].items():
        for j in range(1+int(k=='match')):
            t = 'float' if j else k
            w,d,lost = 0,0,0
            for a,z in reversed(slots):
                u,v = groups[0][a][3][j],groups[1][z][3][j]
                w += u<v
                d += u==v
                lost += u>v
                if j:
                    p,q = groups[0][a][3][0],groups[1][z][3][0]
                    changes += (p<q,p==q)!=(u<v,u==v)
            assert [w,d,lost]==[r[t+col] for col in 'WDL']
    assert r['changed']==changes
    if r['matchW']+r['matchD']+r['matchL']:
        return F(r['matchW']-r['matchL'],2*len(info['sets']['match']))


def decision(bins):
    def stat(cells):
        v = [t for k in cells for t in bins[k]]
        return sum(v)*100/len(v) if v else NA
    j = stat(bins)
    drops = {k:stat(set(bins)-{k}) for k in bins}
    if sum(map(len,bins.values()))<1024 or min(map(len,bins.values()))<128:
        verdict = 'support'
    elif j>=5 and min(drops.values())>0:
        verdict = 'late'
    elif j<=-5 and max(drops.values())<0:
        verdict = 'early'
    else:
        verdict = 'pause'
    return j,drops,verdict
