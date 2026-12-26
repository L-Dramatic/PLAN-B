"""Pinned files only. First and last footers before all other transfers."""
from common import *
from transport import traffic,get
import shutil
import pyarrow as pa
import pyarrow.parquet as pq

pa.set_cpu_count(1)
pa.set_io_thread_count(1)
FRONT = ['step','uid','prompt_token_ids','gts']
ANS = ['response_token_ids','score','acc']
LP = ['rollout_log_probs']


def schema(path):
    t = pa.types
    with pq.ParquetFile(path) as f:
        assert f.metadata.num_rows==4096
        fields = f.schema_arrow
        names = FRONT+ANS+LP
        types = [fields.field(c).type for c in names]
        u,v,x,g,y,r,a,p = types
        assert t.is_integer(u) and all(t.is_string(k) or t.is_large_string(k) for k in [v,g])
        assert all(t.is_list(k) or t.is_large_list(k) for k in [x,y,p])
        assert all(t.is_integer(k.value_type) for k in [x,y])
        assert all(t.is_floating(k) for k in [r,a,p.value_type])
        return dict(zip(names,map(str,types)))


def path(s):
    assert s in STEPS
    return P/f'data/step-{s:04d}.parquet'


def batches(s,cols,size=128):
    with pq.ParquetFile(path(s),pre_buffer=False) as f:
        n = 0
        for b in f.iter_batches(batch_size=size,columns=cols,use_threads=False):
            assert b.schema.names==cols
            yield b
            n += len(b)
        assert n==4096


def run():
    cfg = guard('freeze')
    assert sha(P/'manifest.json')==cfg['manifest']
    manifest = read(P/'manifest.json')
    assert manifest['repo']==REPO and manifest['revision']==REV
    files = manifest['files']
    remaining = 0
    for s in STEPS:
        p,v = path(s),files[str(s)]
        assert v['path']==p.relative_to(P).as_posix()
        if p.exists():
            assert p.stat().st_size==v['size'] and sha(p)==v['expected']
        else:
            remaining += v['size']
    typ = None
    for i,s in enumerate([1,1000,*STEPS[1:-1]]):
        budget()
        assert remaining+traffic()<=MAX_HF and remaining+disk()<9*2**30
        assert shutil.disk_usage(P).free>remaining+2**30
        p,v = path(s),files[str(s)]
        p.parent.mkdir(exist_ok=True)
        if not p.exists():
            tmp = p.with_suffix('.part')
            with tmp.open('xb') as stream:
                size = get(f'https://huggingface.co/datasets/{REPO}/resolve/{REV}/'+v['path'],str(s),stream,v['size'])
            assert size==v['size']==tmp.stat().st_size and sha(tmp)==v['expected']
            tmp.rename(p)
            remaining -= size
        current = schema(p)
        if typ is None:
            typ = current
            print(typ,flush=True)
        assert current==typ
        p.chmod(stat.S_IREAD)
        if (i+1)%4==0 or i<2:
            print('checked',i+1,'HF',traffic(),now(),flush=True)
    save(P/'schema.json',typ)
    lock('inputs',['schema.json','traffic.jsonl',*[v['path'] for v in files.values()]],'freeze')


if __name__=='__main__':
    run()
