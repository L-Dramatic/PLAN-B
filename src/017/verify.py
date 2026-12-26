"""Read independent projections, compare all coefficients, then seal both matrices."""
from ledger import *
import alternate,domain


def verify():
    guard('scores')
    params = domain.universe()[2]
    original = load('original.bin')
    ref = load('marked.bin')
    blind = load('blind.bin')
    values = {}
    for q,(pair,gold) in original.items():
        for clean in (False,True):
            raw = alternate.solve(pair,gold,clean,params)
            if raw!=(blind[q,clean],*ref[q,clean]):
                dump(P/'first_mismatch.bin',(q,clean,raw))
                raise ValueError('independent calculation mismatch')
            values[q,clean] = raw[-1]
    dump(P/'independent.bin',values)
    seal('verified',[P/'independent.bin'],'scores')


if __name__=='__main__':
    verify()
