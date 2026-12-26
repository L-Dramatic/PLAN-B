"""Revisit raw prompt groups, responses and probabilities, then audit the paired ledger."""
from common import *
import independent as alt
import pyarrow as pa,pyarrow.parquet as pq
import math
from collections import Counter,defaultdict
from fractions import Fraction as F
from array import array

pa.set_cpu_count(1)
pa.set_io_thread_count(1)


def check():
    guard('scores')
    mapping,uids,refs,kept = load('binding.bin')
    expected,lengths = load('pairs.bin')
    values,rows = load('scores.bin')
    by = {r['qid']:r for r in rows}
    assert len(rows)==len(kept) and by.keys()==kept.keys()
    keys = {z:q for q,(z,_) in mapping.items()}
    seen,tags = defaultdict(list),defaultdict(set)
    bins = {a+b:[] for a in ('E1','E2') for b in ('L1','L2')}
    cache,done = {},set()
    material,checks = Counter(),Counter()
    for step in STEPS:
        path = P/f'data/step-{step:04d}.parquet'
        with pq.ParquetFile(path) as source:
            names = ['step','uid','prompt_token_ids','gts','response_token_ids','score','acc','rollout_log_probs']
            j = 0
            for batch in source.iter_batches(batch_size=64,columns=names,use_threads=False):
                d = dict(zip(batch.schema.names,batch.columns))
                for off in range(0,len(batch),16):
                    loc = step,j
                    bucket = d['prompt_token_ids'].slice(off,16).to_pylist()
                    assert all(t==bucket[0] for t in bucket)
                    z = array('i',bucket[0]).tobytes()
                    q = keys[z]
                    assert d['step'].slice(off,16).to_pylist()==[step]*16
                    assert d['uid'].slice(off,16).to_pylist()==[uids[loc]]*16
                    tags[q].update(d['gts'].slice(off,16).to_pylist())
                    seen[q].append(loc)
                    selected = q in kept and loc in kept[q][:2]
                    if selected or j in (0,255):
                        g = []
                        for k in range(16):
                            seq = d['response_token_ids'][off+k].as_py()
                            a = d['rollout_log_probs'][off+k].values.to_numpy().tolist()
                            reward = d['score'][off+k].as_py()
                            assert reward==d['acc'][off+k].as_py() in (0,1)
                            assert len(seq)==len(a)==lengths[step][16*j+k]
                            v = F(sum(round(1000000.0*x) for x in a),len(seq)),math.fsum(a)/len(seq)
                            assert v==values[step][16*j+k]
                            g.append((array('i',seq).tobytes(),reward,alt.flags2(seq),v))
                            checks['rows'] += 1
                        checks['end_groups'] += int(j in (0,255))
                        if selected:
                            if step<937:
                                cache[q] = g
                            else:
                                pair = cache.pop(q),g
                                result = alt.match([[(v,y,f) for v,y,f,t in side] for side in pair],len(bucket[0]))
                                ref = expected[q].copy()
                                ref.pop('reason')
                                assert ref==result
                                r = by[q]
                                val = alt.check_result(r,pair,result)
                                early = seen[q][0][0]
                                cell = 'E'+str(1+(early-1)//32)+'L'+str(1+(step-937)//32)
                                assert cell==r['cell']
                                if val is not None:
                                    bins[cell].append(val)
                                checks['balanced'] += int(all(result['raw']))
                                if result['triple']:
                                    u,v,w = result['triple'][-3:]
                                    material.update(dict(N3=1,SE=u,SL=v,SA=w))
                                done.add(q)
                    j += 1
            assert j==256
        budget()
        if step%16==0:
            print('crosschecked',step,now(),flush=True)
    assert not cache and done==set(kept) and checks['end_groups']==256
    recon = {}
    for q,positions in seen.items():
        z,o = mapping[q]
        assert positions==o and tags[q]==refs[z]
        e = [v for v in positions if v[0]<937]
        l = positions[len(e):]
        if e and l and len(tags[q])==1 and all(isinstance(g,str) and g.strip() for g in tags[q]):
            recon[q] = e[0],l[0],len(e),len(l),len(z)//4
            assert (by[q]['repeatE'],by[q]['repeatL'])==(int(len(e)>1),int(len(l)>1))
    assert recon==kept and len(seen)==len(mapping)
    j,drops,verdict = alt.decision(bins)
    save(P/'verified.json',dict(counts=checks,questions=len(recon),J=j,drops=drops,verdict=verdict,
        material={k:material[k] for k in ('N3','SE','SL','SA')},ready=int(material['N3']>=1024 and min(material['SE'],material['SL'])>=512000)))
    lock('verified',['verified.json'],'scores')


if __name__=='__main__':
    check()
