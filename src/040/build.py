"""Restricted Arrow take and construction of the blind feed."""
from common import *
import re,random
COLS=['prompt','response_a','response_b','criteria_x','criteria_y','scenario_x','scenario_y']
CONDS=('A','A0','K','K0')
def norm(t):
    return unicodedata.normalize('NFC',t.replace('\r\n','\n').replace('\r','\n')).strip()
def mapping(text):
    # Decode only the two arrays from the pinned 033 map.
    def take(k):
        at=re.search('"'+k+r'"\s*:\s*(?=\[)',text).end()
        return json.JSONDecoder().raw_decode(text,at)[0]
    return [{k:r[k] for k in ('key','index','hashes','answer_pair')} for r in take('keys')],take('length')
def layout(keys,lens,n=1024):
    assert len(keys)==n and n%4==0 and len(lens)==8*n
    assert all(type(x)==int and x>=0 for x in lens)
    assert all(lens[i:i+8]==lens[i:i+2]*4 for i in range(0,len(lens),8))
    for name in ('key','index','answer_pair'):
        assert len({q[name] for q in keys})==n
    assert all(type(q['index'])==int and 0<=q['index']<10167 for q in keys)
    b=[q['key'].encode() for q in keys]
    order=sorted(range(n),key=lambda i:(hashlib.sha256(b'plan-b-035-v1|'+b[i]).digest(),b[i]))
    ranks=sorted((hashlib.sha256(('plan-b-035-v1|'+q['key']).encode()).hexdigest(),q['key'].encode()) for q in keys)
    rev={k:i*4//n for i,(_,k) in enumerate(ranks)}
    assert all(rev[b[i]]==j*4//n for j,i in enumerate(order))
    out=[]
    for i,q in enumerate(keys):
        a,c=lens[8*i:8*i+2]
        out.append(dict(key=q['key'],index=q['index'],fold=rev[b[i]],near=10*abs(a-c)<=max(a,c)))
    return out
def check_fields(q,row):
    assert set(row)==set(COLS) and all(type(row[k]) is str and q['hashes'][k]==sig(row[k]) for k in COLS)
    assert sig(norm(row['prompt']))==q['key']
    assert sig(sorted(norm(row[k]) for k in COLS[1:3]))==q['answer_pair']
def run():
    import pyarrow as pa,pyarrow.parquet as pq
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    assert pa.cpu_count()==pa.io_thread_count()==1 and pa.__version__==read(R/'protocol.json')['arrow']
    write(P/'first.json',dict(at=now()))
    keys,lens=mapping(source('build',MAP).read_text('utf8'))
    full=read(source('build',MAP))
    routing={k:full[k] for k in ('order','inverse','tokens','hashes')}
    write(P/'oldroute.json',routing)
    questions=layout(keys,lens)
    assert sum(q['near'] for q in questions)==421
    indices=[r['index'] for r in questions]
    src=pq.ParquetFile(source('build',RAW),memory_map=False,pre_buffer=False)
    assert src.metadata.num_rows==10167
    data=src.read(columns=COLS,use_threads=False).take(pa.array(indices)).to_pylist()
    src.close()

    for q,row in zip(keys,data,strict=True):
        check_fields(q,row)
    write(P/'projected.json',[questions,data])
    write(P/'questions.json',questions)
    seal('build',['questions.json','oldroute.json','projected.json','first.json'])
