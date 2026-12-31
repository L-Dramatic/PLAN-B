"""One pair at a time. No routing, labels or history."""
from core import *
from fractions import Fraction
from math import gcd

def score(U,V):
    d=len(U)+len(V)
    return Fraction(2*len(U&V),d) if d else Fraction(0)

def merge(a,b):
    i=j=common=0
    while i<len(a) and j<len(b):
        if a[i]==b[j]:
            common+=1
            i+=1
            j+=1
        elif a[i]<b[j]:
            i+=1
        else:
            j+=1
    d=len(a)+len(b) or 1
    k=gcd(common*2,d)
    return common*2//k,d//k

def both(a,b):
    assert sorted(set(a))==a and sorted(set(b))==b
    s=score(set(a),set(b))
    p,q=merge(a,b)
    assert (s.numerator,s.denominator)==(p,q) and 0<=p<=q
    return [[s.numerator,s.denominator],[p,q]]

def run():
    verify('build',['pairs.jsonl'])
    with (P/'pairs.jsonl').open(encoding='utf8') as stream,(P/'scores.jsonl').open('x',encoding='ascii') as out:
        for i,line in enumerate(stream,1):
            print(json.dumps(both(*json.loads(line))),file=out)
    assert i==16384
    seal('predict',['scores.jsonl'])
