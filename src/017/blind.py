"""Blind polynomial masses, all capacities, no labels or private features in decisions."""
from ledger import *
from integral import frequency,polynomial,check_capacity,size,D
from domain import tables
from export17 import csv_bytes


def blind():
    cfg = guard('binding')
    for k,v in tables().items():
        assert hashlib.sha256(csv_bytes(v)).hexdigest()==cfg['domain'][k]
    data = load('features.bin')
    mass = {}
    for c in data:
        for q,pair in data[c].items():
            for clean in (False,True):
                f = frequency(pair,clean)
                t = polynomial(f)
                total = check_capacity(t,*size(f))
                assert total<=D and (clean or total==D)
                mass[q,clean] = t
        budget()
    f = P/'blind.bin'
    dump(f,mass)
    seal('blind',[f],'binding')


if __name__=='__main__':
    blind()
