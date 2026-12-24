"""Heap clock. No decoding of external records and no evaluation labels."""
import gzip
from store import *
from heap_engine import run


def trial(item,slots):
    def draw(i):
        j = slots[i]
        return item['votes'][j],item['d'][j]
    runs = {m:run(m,draw) for m in REAL}
    s = runs['S0']
    n = s['n']
    assert s['T']==s['W']==sum(item['d'][j] for j in slots[:n])
    before = s
    for m,t in runs.items():
        assert t['winner']==s['winner'] and t['n']==len(t['consumed'])==t['issued']==t['finished']==n
        assert not t['cancelled'] and not t['cut'] and t['W']==s['W']
        assert t['certified']==(0 if m=='S0' else n) and 1<=t['peak']<=(1 if m=='S0' else 4)
        assert sum(t['tau'])==t['T']<=before['T'] and 4*t['T']>=t['W']
        assert sum(i*x for i,x in enumerate(t['tau'],1))==t['W'] and max(t['cost'])<=t['T']
        assert all(b<=a for a,b in zip(before['starts'],t['starts'],strict=True))
        before = t
    return runs


if __name__=='__main__':
    guard('paired')
    cells = read(P/'paired.json')['cells']
    assert 'H4' in cells
    logs = []
    for c in cells:
        items = read(P/(c+'.pool'))
        perm = (P/(c+'.bin')).read_bytes()
        for b,name in blocks(c):
            f = P/(name+'.gz')
            with gzip.open(f,'xt',encoding='utf8',compresslevel=1) as log:
                for i,item in sorted(enumerate(items),key=lambda x:x[1]['qid']):
                    for seed in range(25*b,25*b+25):
                        for side in 'AB':
                            start = (seed*30+i)*128+32*(side=='B')
                            slots = perm[start:start+32]
                            tag = [c,item['qid'],seed,side]
                            try:
                                runs = trial(item,slots)
                            except Exception:
                                import sys
                                frame = sys.exc_info()[2].tb_next.tb_frame
                                check(False,'heap trial',tag,list(slots),frame.f_locals.get('runs'))
                            log.write(json.dumps([tag,list(slots),runs],separators=(',',':'))+'\n')
            logs.append(f)
    seal('schedule',logs)
    print('No-label logs sealed',len(logs),now())
