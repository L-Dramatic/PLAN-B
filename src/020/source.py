"""Field whitelist and stage log. Never request text or gts."""
from common import *
import pyarrow as pa
import pyarrow.parquet as pq
import numpy as np
pa.set_cpu_count(1)
pa.set_io_thread_count(1)

FIELDS = dict(bind=['step','uid','prompt_token_ids'],pairs=['response_token_ids'],
              actions=['rollout_log_probs'],reward=['score','acc'])
FIELDS['verify'] = sum(FIELDS.values(),[])


def batches(stage,s,size=128):
    assert s in STEPS and sys.argv[1]==stage
    cols = FIELDS[stage]
    path = f'data/step-{s:04d}.parquet'
    assert sha(OLD/path)==read(R/'protocol.json')['history']['files'][path]
    with (P/(stage+'.access')).open('a') as f:
        f.write(json.dumps(dict(at=now(),step=s,columns=cols))+'\n')
    with pq.ParquetFile(OLD/path,pre_buffer=False) as f:
        assert f.metadata.num_rows==4096
        n = 0
        for b in f.iter_batches(batch_size=size,columns=cols,use_threads=False):
            assert len(b)%16==0 and set(b.schema.names)==set(cols)
            yield [b.column(b.schema.get_field_index(c)) for c in cols]
            n += len(b)
        assert n==4096


def tokens(s,lim):
    assert s.is_valid and not s.values.null_count
    a = s.values.to_numpy()
    assert a.dtype.kind in 'iu' and 1<=len(a)<=lim and a.min()>=0 and a.max()<=151935
    return a.astype('<i4',copy=False)


def half(s):
    assert s in STEPS
    return 'E1' if s<=32 else 'E2' if s<=64 else 'L1' if s<=968 else 'L2'
