"""Rebind only the existing unlabelled features, mapping and byte permutations."""
import numpy as np
from collections import Counter
from store import *


if __name__=='__main__':
    cfg = guard('tests')
    items,stream = inputs()
    assert Counter(x['fold'] for x in items)=={j:40 for j in range(5)}
    assert all(set(x)=={'qid','fold','answers','fees'} and len(x['fees'])==len(x['answers'])==128
               and all(type(v)==int and v>=0 for v in x['fees'])
               and all(type(v)==str for v in x['answers']) for x in items)
    for seed in range(100):
        rng = np.random.RandomState(seed)
        for j in range(200):
            arr = np.arange(128)
            rng.shuffle(arr)
            offset = 128*(seed*200+j)
            assert arr.astype('uint8').tobytes()==stream[offset:offset+128]
            assert len(set(stream[offset:offset+64]))==64
    save(P/'source.json',dict(time=now(),permutations=20000,folds=[40]*5,
         feature=sha(OLD/'features.json'),mapping=sha(OLD/'map.json'),stream=sha(OLD/'permutations.bin')))
    seal('input',[P/'source.json'])
    print('Input bound',now())
