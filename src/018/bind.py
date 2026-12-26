"""No gold access. Bind the locked answer/length views by the old private keys."""
from ledger import *
import hmac


def bind():
    cfg = guard('freeze')
    assert cfg['history']==history()
    key,names = read(OLD/'secret.json')
    assert len(names)==len(set(names.values()))==60
    for s,q in names.items():
        assert s==' '.join(s.split()) and s and hmac.digest(bytes.fromhex(key),s.encode(),'sha256').hex()[:16]==q
    features = {}
    ids = {}
    for c in CELLS:
        raw = read(OLD/(c+'.pool'))
        assert len(raw)==30
        features[c] = {}
        for item in raw:
            x,d = item['answers'],item['d']
            assert type(x)==type(d)==list and len(x)==len(d)==128
            assert all(type(v)==str for v in x) and all(type(v)==int and v>=0 for v in d)
            q = item['qid']
            assert q in names.values() and q not in features[c]
            features[c][q] = list(zip(x,d,strict=True))
        ids[c] = set(features[c])
    assert ids['H4']==ids['H1'] and ids['A4']==ids['A1'] and not ids['H4']&ids['A4']
    data = {c:{q:(features[c+'4'][q],features[c+'1'][q]) for q in sorted(ids[c+'4'])} for c in 'HA'}
    f = P/'features.bin'
    dump(f,data)
    from domain import domain
    d = P/'policy.bin'
    dump(d,domain())
    assert digest(d)==cfg['policy']
    seal('binding',[f,d],'freeze')


if __name__=='__main__':
    bind()
