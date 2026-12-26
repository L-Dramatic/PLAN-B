from common import *
from metrics import *


def publish():
    guard('verified')
    data,info = load('ledger.bin')
    out = compute(data,info)
    out['quality'] = [dict(pool=k,**v) for k,v in sorted(read(P/'flags.json').items())]
    out['reference'] = read(P/'reference.json')
    out['questions'] = info
    keys = sorted(data)
    for i in range(0,len(keys),500):
        group = keys[i:i+500]
        out[f'cross_{i//500:02d}'] = [data[q][0][mode][c] for q in group for mode in MODES for c in CATS]
        out[f'within_{i//500:02d}'] = [r for q in group for r in data[q][1]]
    manifest = {}
    for k,v in out.items():
        name = k+'.csv'
        b = csv_bytes(v)
        assert len(b)<800*1024
        put(P/name,b)
        put(R/name,b)
        manifest[name] = dict(bytes=len(b),sha256=sha(P/name),rows=len(v))
    save(P/'manifest.json',manifest)
    put(R/'manifest.json',(P/'manifest.json').read_bytes())
    lock('public',['manifest.json',*manifest],'verified')


if __name__=='__main__':
    publish()
