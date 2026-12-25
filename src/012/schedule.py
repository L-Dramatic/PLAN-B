"""No-label trace, no S0 oracle supplied to any controller."""
from store import *
import gzip
from primary import run


def validate(rs):
    s,g = rs['S0'],rs['G']
    n,w = s['n'],s['work']
    assert s['V']==w==g['work'] and len(g['starts'])==n
    for m,r in rs.items():
        assert r['winner']==s['winner'] and r['n']==n and r['cost'][:n]==s['cost']
        assert None not in r['ends'][:n] and r['V']==max(r['ends'][:n])
        assert sum(r['tau'])==r['V'] and sum(i*z for i,z in enumerate(r['tau'],1))==r['work']
        if m in ('F','R'):
            assert len(r['starts'])<=n+1 and r['work']-w==r['events'][-1][7]<=w//20
            assert all(a<=b for a,b in zip(r['ends'][:n],g['ends'],strict=True))
            assert m=='R' or sum(r['pre'])<=w//20


if __name__=='__main__':
    guard('paired')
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
                                for m in MODES:
                                    rs[m] = run(m,draw)
                                validate(rs)
                            except Exception:
                                check(False,'first event failure',key,m,rs)
                            f.write(json.dumps([key,list(slots),rs],separators=(',',':'))+'\n')
            logs.append(path)
        print('Sealed stream set ready',cell,now(),flush=True)
    seal('schedule',logs)
