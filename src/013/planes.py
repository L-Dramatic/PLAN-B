# PLAN-B 012 read-only math or pairing adapted for 013.
# Locked PLAN-B 011 vertex routines, used at r=5/2 only.
"""Independent H-representation by solving boundary triples over rationals."""
from itertools import combinations
from fractions import Fraction as F
from functools import cache


@cache
def points(r):
    # Variables are f2,f3,f4. Rows encode Ax <= b.
    rows = [(-1,0,0,-1),(1,0,0,2),(1,-1,0,0),(-3,2,0,0),
            (0,1,-1,0),(0,-4,3,0),(0,0,1,F(4,r))]
    result = set()
    for triple in combinations(rows,3):
        mat = [list(map(F,t)) for t in triple]
        for i in range(3):
            piv = next((j for j in range(i,3) if mat[j][i]),None)
            if piv is None:
                break
            mat[i],mat[piv] = mat[piv],mat[i]
            mat[i] = [v/mat[i][i] for v in mat[i]]
            for j in range(3):
                if j!=i:
                    mat[j] = [x-mat[j][i]*y for x,y in zip(mat[j],mat[i])]
        else:
            x,y,z = [line[-1] for line in mat]
            if all(a*x+b*y+c*z<=d for a,b,c,d in rows):
                result.add((F(1),x,y,z))
    return result


def solve(p,q,r):
    if sum(p)==0:
        return 'NA','NA'
    def total(t,v):
        return t[0]+t[1]*v[1]+t[2]*v[2]+t[3]*v[3]
    ratios = {v:total(q,v)/total(p,v) for v in points(r)}
    high = max(ratios.values())
    return 1-high,min(v for v,t in ratios.items() if t==high)
