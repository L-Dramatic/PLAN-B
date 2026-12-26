"""Locked transfer, masked comparisons, question and pattern contributions."""
from ledger import *
from choose import matrices
from export17 import scored,create,csv_bytes
import explain,domain


if __name__=='__main__':
    guard('both_sources')
    data,independent = matrices()
    proof = load('marked.bin')
    raw = scored(data,proof,load('features.bin'),load('blind.bin'))
    results = create(data,load('fits.bin'),independent,raw)
    results['examples'] = explain.examples(data,proof,results['transfer'])
    paths = []
    for k,t in {**domain.tables(),**raw,**results}.items():
        path = P/'public'/(k+'.csv')
        put(path,csv_bytes(t))
        paths.append(path)
    assert (P/'selection.csv').read_bytes()==(P/'public/selection.csv').read_bytes()
    seal('transfer',paths,'both_sources')
    print(results['decision'])
