# Reuses locked 012 settlement and data layout, with 013 stage guards.
"""No-label trace, no S0 oracle supplied to any controller."""
from store import *
import gzip
from primary import run


if __name__=='__main__':
    guard('restore')
    logs = []
    for cell in CELLS:
        pool = read(OLD/(cell+'.pool'))
        perm = (OLD/(cell+'.bin')).read_bytes()
        for b,name in blocks(cell):
            path = P/(name+'.gz')
            with gzip.open(path,'xt',encoding='utf8',compresslevel=1) as f:
                for j,r in sorted(enumerate(pool),key=lambda a:a[1]['qid']):
                    for seed in range(25*b,25*b+25):
                        for side in 'AB':
                            key = [cell,r['qid'],seed,side]
                            start = 128*(seed*30+j)+32*(side=='B')
                            slots = perm[start:start+32]
                            def draw(i):
                                k = slots[i]
                                return r['votes'][k],r['d'][k]
                            rs = {}
                            try:
                                for m in NEW:
                                    rs[m] = run(m,draw)
                            except Exception:
                                check(False,'first event failure',key,m,rs)
                            f.write(json.dumps([key,list(slots),rs],separators=(',',':'))+'\n')
            logs.append(path)
        print('Sealed stream set ready',cell,now(),flush=True)
    seal('schedule',logs)
