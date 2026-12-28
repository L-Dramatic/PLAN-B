"""Parquet projection. Prompt grouping precedes candidate block access."""
from common import *
from views import normalize

HEAD=['id','prompt']
CONTEXT=['criteria_x','criteria_y','scenario_x','scenario_y']
ANS=['response_a','response_b']
ALL=HEAD+ANS+CONTEXT

def order(ids,prompts,skip=256,n=2048):
    names=[normalize(x) for x in prompts]
    blocked=set(names[:skip])
    groups={}
    for i,(v,x) in enumerate(zip(ids,names,strict=True)):
        if x in blocked:
            continue
        assert type(v)==int or isinstance(v,str) and v.isdecimal()
        groups[x]=min(groups.get(x,(int(v),i)),(int(v),i))
    def rank(x):
        return hashlib.sha256(('plan-b-032-v1\n'+x).encode()).digest(),x.encode()
    chosen=sorted(groups,key=rank)[:n]
    assert len(chosen)==n and not blocked.intersection(chosen)
    return [groups[x][1] for x in chosen]

def project(f,expected,skip,n,save=None):
    import pyarrow as pa,pyarrow.parquet as pq
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    src=pq.ParquetFile(f,memory_map=False,pre_buffer=False)
    assert src.metadata.num_rows==expected
    cols=src.read(columns=HEAD,use_threads=False)
    which=order(cols['id'].to_pylist(),cols['prompt'].to_pylist(),skip,n)
    if save:
        write(save,which)
    # Only whitelisted fields and only pool rows cross the projection boundary.
    body=src.read(columns=ANS+CONTEXT,use_threads=False).take(pa.array(which))
    out=cols.take(pa.array(which)).to_pylist()
    for i,d in enumerate(body.to_pylist()):
        out[i].update(d)
        assert set(out[i])==set(ALL)
    return out

def real():
    lock()
    write(P/'first.json',dict(at=now()))
    pool=project(DATA,10167,256,2048,P/'pool_positions.json')
    write(P/'pool.json',pool)
    seal('pool',['pool.json','pool_positions.json','first.json'])
    print('pool locked',len(pool),now())

if __name__=='__main__':
    meter('project',real)
