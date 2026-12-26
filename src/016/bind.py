"""Bind only unlabelled features. Prohibit every V access before a passing D receipt."""
from lock16 import *
import numpy as np
from collections import Counter


def bind(stage):
    last = 'freeze' if stage=='D' else 'D_pass'
    cfg = guard(last)
    logs = history(stage,cfg)
    files = []
    for cell in (['D'] if stage=='D' else ['H4','A4']):
        n = 200 if cell=='D' else 30
        raw = read(D/'features.json' if cell=='D' else V/(cell+'.pool'))
        ids = [r['qid'] for r in raw]
        assert len(set(ids))==len(raw)==n and all(re.fullmatch('[a-f0-9]{16}',q) for q in ids)
        if cell=='D':
            assert ids==read(D/'map.json') and Counter(x['fold'] for x in raw)=={k:40 for k in range(5)}
        data = []
        for x in raw:
            a = x['answers']
            d = x['fees' if cell=='D' else 'd']
            assert type(a)==type(d)==list and len(a)==len(d)==128
            assert all(type(v)==str for v in a) and all(type(v)==int and v>=0 for v in d)
            data.append([x['qid'],x.get('fold',''),a,d])
        perm = (D/'permutations.bin' if cell=='D' else V/(cell+'.bin')).read_bytes()
        assert len(perm)==n*128*100
        for seed in range(100):
            rng = np.random.RandomState(seed)
            for j in range(n):
                x = np.arange(128)
                rng.shuffle(x)
                pos = (seed*n+j)*128
                assert perm[pos:pos+128]==x.astype('uint8').tobytes()
        f,g = P/(cell+'.features'),P/(cell+'.order')
        save(f,data)
        put(g,perm)
        files.extend([f,g])
    info = P/(stage+'_bind.json')
    save(info,dict(history=logs,permutations=20000 if stage=='D' else 6000))
    seal(stage+'_bind',files+[info],last)


if __name__=='__main__':
    bind(sys.argv[1])
