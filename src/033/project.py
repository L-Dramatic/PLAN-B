"""Isolated Arrow projection. No old scores or feedback, no test file."""
from common import *
from views import normalize
ANS=['response_a','response_b']
K=['criteria_x','criteria_y']
S=['scenario_x','scenario_y']

def ranks(ids,prompts,skip=256,n=4096):
    keys=list(map(normalize,prompts))
    exclude=set(keys[:skip])
    lookup={}
    for i,(v,x) in enumerate(zip(ids,keys,strict=True)):
        if x not in exclude:
            a=(int(v),i)
            lookup[x]=min(a,lookup.get(x,a))
    def key(x):
        return hashlib.sha256(('plan-b-032-v1\n'+x).encode()).digest(),x.encode()
    result=[lookup[x][1] for x in sorted(lookup,key=key)[:n]]
    assert len(result)==n and len(set(keys[j] for j in result))==n
    return result

def pair(row):
    return sig(sorted(normalize(row[a]) for a in ANS))

def run():
    import pyarrow as pa,pyarrow.parquet as pq
    lock()
    assert inputs()==read(OUT/'inputs.json')
    write(P/'first.json',dict(at=now()))
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    src=pq.ParquetFile(DATA,memory_map=False,pre_buffer=False)
    assert src.metadata.num_rows==10167
    t=src.read(columns=['id','prompt'],use_threads=False)
    ix=ranks(t['id'].to_pylist(),t['prompt'].to_pylist())
    old=ix[:2048]
    assert old==read(cache('032','pool_positions.json'))
    mapped=read(cache('032','mapping.json'))
    loc=[old[q['pool']] for q in mapped]
    assert len(loc)==len(set(loc))==1024
    def take(cols,which):
        return src.read(columns=cols,use_threads=False).take(pa.array(which)).to_pylist()
    history=take(['prompt']+ANS,old)
    keys=dict(prompt=[sig(normalize(r['prompt'])) for r in history],
              pairs=[pair(r) for r in history if all(type(r[k])==str and normalize(r[k]) for k in ANS)],
              answer=[sig(normalize(r[k])) for r in history for k in ANS if type(r[k])==str and normalize(r[k])],
              scenario=[q['field_hash'][k] for q in mapped for k in S])
    write(P/'exclude.json',keys)
    write(P/'old_K.json',take(['prompt']+ANS+K,loc))
    write(P/'candidate.json',take(['prompt']+ANS+K+S,ix[2048:]))
    write(P/'candidate_index.json',ix[2048:])
    seal('projection',['old_K.json','candidate.json','candidate_index.json','exclude.json','first.json'])

if __name__=='__main__':
    meter('project',run)
