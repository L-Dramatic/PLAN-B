"""Recover linear cells without using 017's arrangement algorithm or scores."""
from pathlib import Path
from fractions import Fraction as F
from itertools import combinations,product
from functools import cache
import csv

H = ('4','31','22','211','1111')
T = tuple(product(range(5),repeat=2))[1:]


def read17(name):
    with (Path('reports/017')/(name+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))


def shapes(a=4,b=4,start=0):
    if not (a or b):
        yield ()
    for i in range(start,len(T)):
        x,y = T[i]
        if x<=a and y<=b:
            for rest in shapes(a-x,b-y,i):
                yield ((x,y),)+rest


def encode(z):
    return '|'.join(str(x)+str(y) for x,y in z)


def state(z):
    return ''.join(map(str,sorted((x for x,y in z if x),reverse=True)))


@cache
def domain():
    zs = list(shapes())
    assert len(zs)==109 and [encode(z) for z in zs]==[v['Z'] for v in read17('patterns')]
    cuts = {F(0),F(1)}
    for z in zs:
        for (a,b),(c,d) in combinations(z,2):
            if a-b!=c-d:
                x = F(d-b,a-b-c+d)
                if 0<x<1:
                    cuts.add(x)
    line = sorted(cuts)
    def signature(w):
        ranks = {(a,b):w*a+(1-w)*b for a,b in T}
        return tuple(tuple(k for k in z if ranks[k]==max(map(ranks.get,z))) for z in zs)
    sig = {signature(x) for x in line+[(a+b)/2 for a,b in zip(line,line[1:])]}
    ws = {int(r['sid']):F(r['w']) for r in read17('parameters') if r['b']=='0' and r['representative']=='1'}
    win = {i:signature(w) for i,w in ws.items()}
    assert len(ws)==len(sig)==25 and sig==set(win.values())
    audit = {(int(r['sid']),int(r['zid'])):(r['winning'],int(r['k'])) for r in read17('winners') if int(r['sid']) in ws}
    assert audit=={(i,j):(encode(z),len(z)) for i,t in win.items() for j,z in enumerate(t)}
    return ws,{z:{i:win[i][j] for i in ws} for j,z in enumerate(zs)}
