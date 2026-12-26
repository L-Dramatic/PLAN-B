from ledger import *
import count

if __name__=='__main__':
    guard('binding')
    b = {q:count.blind(pair) for group in load('features.bin').values() for q,pair in group.items()}
    assert len(b)==60
    dump(P/'blind.bin',b)
    seal('blind',[P/'blind.bin'],'binding')
