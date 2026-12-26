"""K only. Stream one trace per original key, without supplied serial or old results."""
from store import *
from online import run
import gzip


if __name__=='__main__':
    guard('paired')
    logs = []
    for c in CELLS:
        pool = read(OLD/(c+'.pool'))
        perm = (OLD/(c+'.bin')).read_bytes()
        for b,name in blocks(c):
            budget()
            path = P/(name+'.gz')
            with gzip.open(path,'xt',encoding='utf8',compresslevel=2) as out:
                for j,obj in sorted(enumerate(pool),key=lambda a:a[1]['qid']):
                    for seed in range(25*b,25*b+25):
                        for side in 'AB':
                            key = [c,obj['qid'],seed,side]
                            offset = (30*seed+j)*128+32*(side=='B')
                            idx = perm[offset:offset+32]
                            def draw(i):
                                s = idx[i]
                                return obj['votes'][s],obj['d'][s]
                            try:
                                trace = run(draw,32)
                            except Exception:
                                check(False,'first online conflict',key)
                            out.write(json.dumps([key,list(idx),trace],separators=(',',':'))+'\n')
            logs.append(path)
        print('online',c,now(),flush=True)
    seal('schedule',logs)
