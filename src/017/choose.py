"""Seal full and leave-one-out source fits simultaneously before transfer."""
from ledger import *
from transfer import choices,selection_table
from export17 import csv_bytes


def matrices():
    raw = load('marked.bin')
    alt = load('independent.bin')
    features = load('features.bin')
    first = {c:{q:(raw[q,False][2],raw[q,True][2]) for q in ids} for c,ids in features.items()}
    second = {c:{q:(alt[q,False],alt[q,True]) for q in ids} for c,ids in features.items()}
    return first,second


if __name__=='__main__':
    guard('verified')
    data,independent = matrices()
    fit = choices(data)
    dump(P/'fits.bin',fit)
    put(P/'selection.csv',csv_bytes(selection_table(fit)))
    seal('both_sources',[P/'fits.bin',P/'selection.csv'],'verified')
