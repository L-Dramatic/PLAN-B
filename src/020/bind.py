from source import *


def split(ids):
    e,l = ids
    test = e.keys() & l.keys()
    refs = (e.keys() | l.keys())-test
    assert not test & refs
    return sorted(test),sorted(refs)


def bind():
    guard('freeze')
    key = {}
    ids = [{},{}]
    index = {}
    for s in STEPS:
        step_ids = set()
        k = 0
        side = ids[int(s>64)]
        for steps,uids,prompts in batches('bind',s):
            for i in range(0,len(steps),16):
                uid = uids[i].as_py()
                assert uid and uid.strip() and uid not in step_ids
                assert uids.slice(i,16).to_pylist()==[uid]*16
                step_ids.add(uid)
                assert steps.slice(i,16).to_pylist()==[s]*16
                z, = set(tokens(t,1024).tobytes() for t in prompts.slice(i,16))
                q = key.setdefault(z,len(key))
                assert q not in side
                side[q] = s,k
                index[s,k] = q
                k += 1
        assert k==len(step_ids)==256
    shared,ref = split(ids)
    assert len(index)==32768 and all(len(v)==16384 for v in ids)
    assert len(shared)==4978 and len(ref)==22812
    assert all(len(set(v)-set(shared))==11406 for v in ids)
    dump('keys.bin',key)
    dump('groups.bin',(ids,index,shared,ref))
    lock('binding',['keys.bin','groups.bin','bind.access'],'freeze')


if __name__=='__main__':
    bind()
