# PLAN-B 012 read-only math or pairing adapted for 013.
"""Check the locked pool, permutation streams and publication keys before use."""
from store import *
import numpy as np


if __name__=='__main__':
    guard('tests')
    info = {}
    for c in CELLS:
        pool = read(OLD/(c+'.pool'))
        perm = (OLD/(c+'.bin')).read_bytes()
        ids = sorted(r['qid'] for r in pool)
        assert len(pool)==len(set(ids))==30 and len(perm)==384000
        for r in pool:
            assert len(r['d'])==len(r['answers'])==len(r['votes'])==128
            assert all(type(v)==int and v>0 for v in r['d'])
            assert all(type(x)==str for x in r['answers'])
            table = {}
            assert [table.setdefault(x,len(table)) for x in r['answers']]==r['votes']
        for seed in range(100):
            rng = np.random.RandomState(seed)
            for j in range(30):
                i = 128*(30*seed+j)
                assert bytes(rng.permutation(128).astype('uint8'))==perm[i:i+128]
        for b,name in blocks(c):
            prior = records(PUB/'repeat'/(name+'.csv'))
            assert [(x['cell'],x['qid'],int(x['seed']),x['side']) for x in prior]==[
                (c,q,k,s) for q in ids for k in range(25*b,25*b+25) for s in 'AB']
        info[c] = dict(questions=len(ids),keys=6000,permutation=sha(OLD/(c+'.bin')),
                       pool=sha(OLD/(c+'.pool')),permutations_matched=len(perm)//128)
    save(P/'paired.json',info)
    seal('paired',[P/'paired.json'])
    print('All cells paired',now())
