"""Enumerate all feasible one- and two-point vertices in original policy order."""
from fractions import Fraction as F
from itertools import combinations,product

ACTIONS = ('G','F','Q1','Q')
TABLES = {'M_'+'_'.join(a):('G',)+a for a in product(ACTIONS,repeat=3)}
LIB = ['G','F','Q','Q1','D_F','D_Q1','D_Q']+list(TABLES)
SETS = {'B'+str(i):LIB[:k] for i,k in enumerate((3,4,7,71))}
SETS['hard'] = ['G','F','D_F']+[k for k,v in TABLES.items() if set(v)<={'G','F'}]


def route(k,d):
    if k not in TABLES:
        return k
    v = TABLES[k][d-1]
    return 'G' if v=='G' else 'P4_'+v


def solve(names,values,cap):
    winner = None
    count = 0
    for i in names:
        x,z = values[i]
        if x<=cap:
            count += 1
            if winner is None or z<winner[0]:
                winner = [F(z),i,'NA',F(0),x]
    for i,j in combinations(names,2):
        a,u = values[i]
        b,v = values[j]
        if min(a,b)<cap<max(a,b):
            count += 1
            # Compare exactly before constructing weights.
            n,d = cap-a,b-a
            if d<0:
                n,d = -n,-d
            val = u*(d-n)+v*n
            if val*winner[0].denominator<winner[0].numerator*d:
                winner = [F(val,d),i,j,F(n,d),cap]
    z,i,j,w,x = winner
    return dict(i=i,j=j,p=1-w,q=w,cost=x,slack=cap-x,Z=z,vertices=count)
