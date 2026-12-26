"""The marked DP uses only the frozen anonymized mapping for scoring."""
from ledger import *
import domain,integral


def score():
    guard('isolate')
    zs,grid,params,winners = domain.universe()
    data = load('features.bin')
    gold = read(P/'labels.json')
    blind = load('blind.bin')
    proofs = {}
    for c in data:
        for q,pair in data[c].items():
            for clean in (False,True):
                f = integral.frequency(pair,clean)
                joint,hit = integral.marked(f,gold[q],blind[q,clean])
                values = integral.score(joint,zs,winners)
                assert all(0<=x<=840*hit for x in values)
                proofs[q,clean] = joint,hit,values
        budget()
    dump(P/'marked.bin',proofs)
    seal('scores',[P/'marked.bin'],'isolate')


if __name__=='__main__':
    score()
