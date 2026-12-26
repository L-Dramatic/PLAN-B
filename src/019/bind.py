"""Only the first four columns are available here."""
from common import *
from fetch import FRONT,batches
from collections import Counter,defaultdict
import secrets,numpy as np


def tokens(s,limit):
    assert s.is_valid and not s.values.null_count
    a = s.values.to_numpy()
    assert a.dtype.kind in 'iu' and 1<=len(a)<=limit and a.min()>=0 and a.max()<=151935
    return a.astype('<i4',copy=False)


def group(s,steps,uids,prompts,seen):
    assert len(steps)==len(uids)==len(prompts)==16
    assert set(steps)=={s} and len(set(uids))==len(set(prompts))==1
    uid = uids[0]
    assert uid and uid.strip() and uid not in seen
    seen.add(uid)
    return prompts[0]


def valid(gts):
    return len(gts)==1 and all(type(g)==str and g.strip() for g in gts)


def bind():
    guard('inputs')
    occ = defaultdict(list)
    refs = defaultdict(set)
    private = {}
    for s in STEPS:
        seen = set()
        k = 0
        for b in batches(s,FRONT):
            assert len(b)%16==0
            for j in range(0,len(b),16):
                steps,uids,seq,gts = b.slice(j,16).columns
                z = group(s,steps.to_pylist(),uids.to_pylist(),[tokens(t,1024).tobytes() for t in seq],seen)
                occ[z].append((s,k))
                refs[z].update(gts.to_pylist())
                private[s,k] = uids[0].as_py()
                k += 1
        assert len(seen)==k==256
        if s%16==0:
            budget()
    mapping,kept = {},{}
    flow = Counter()
    for z,order in occ.items():
        q = secrets.token_hex(12)
        assert q not in mapping
        mapping[q] = (z,order)
        E,L = [[p for p in order if (p[0]<=64)==early] for early in (True,False)]
        for window,v in zip('EL',(E,L)):
            flow[window+'_unique'] += int(bool(v))
            flow[window+'_extra'] += max(0,len(v)-1)
            flow[window+'_repeated'] += int(len(v)>1)
            flow[window+'_only'] += int(bool(v) and not (E and L))
        flow['gts_all'] += int(not valid(refs[z]))
        if E and L:
            flow['intersection'] += 1
            flow['once_both'] += int(len(E)==len(L)==1)
            if not valid(refs[z]):
                flow['gts_excluded'] += 1
                continue
            kept[q] = (min(E),min(L),len(E),len(L),len(z)//4)
    flow.update(dict(groups=len(private),within_group_repeats=15*len(private),eligible=len(kept)))
    dump('binding.bin',(mapping,private,refs,kept))
    save(P/'flow.json',flow)
    lock('binding',['binding.bin','flow.json'],'inputs')


if __name__=='__main__':
    bind()
