from common import *
from fetch import LP,batches
from selection import outcome
from fractions import Fraction as F
import math,numpy as np


def scale(a):
    assert np.isfinite(a).all() and a.max()<=1e-5
    assert a.min()>=-2**62/len(a)/10**6
    return F(int(np.rint(a*1e6).astype(np.int64).sum()),len(a)),math.fsum(a.tolist())/len(a)


def run():
    guard('pairs')
    data,lengths = load('pairs.bin')
    kept = load('binding.bin')[-1]
    all_values = {}
    low,high,pos,n = math.inf,-math.inf,0,0
    for s in STEPS:
        vals = []
        for batch in batches(s,LP):
            for item in batch.column(0):
                assert item.is_valid and not item.values.null_count
                a = item.values.to_numpy().astype('float64',copy=False)
                assert len(a)==lengths[s][len(vals)]
                vals.append(scale(a))
                low,high = min(low,float(a.min())),max(high,float(a.max()))
                pos += int(np.count_nonzero(a>0))
                n += len(a)
        assert len(vals)==4096
        all_values[s] = vals
        budget()
    assert n==read(P/'quality.json')['tokens']
    rows = []
    for q in sorted(kept):
        values = [all_values[s][16*k:16*k+16] for s,k in kept[q][:2]]
        rows.append(outcome(q,kept[q],data[q],values))
    dump('scores.bin',(all_values,rows))
    save(P/'logp.json',dict(minimum=low,maximum=high,positive=pos,tokens=n))
    lock('scores',['scores.bin','logp.json'],'pairs')


if __name__=='__main__':
    run()
