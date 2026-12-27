"""Input checks. The registry is filtered before any per-record inspection."""
import io,gzip,statistics,math
from source import *

def registry():
    raw=json.loads(read('evidence/registry.json'))['records']
    assert len(raw)==565
    chosen=[r for r in raw if r['teacher']=='T1' and r['benchmark']=='GSM8K'
            and r['student'] in ST and r['method'] in METHOD.values()]
    assert len(chosen)==8
    out={}
    for f,v in whitelist().items():
        if 'group' in v:
            s,m=v['student'],v['group']
            r,=[a for a in chosen if a['student']==s and a['method']==METHOD[m]]
            assert f=='evidence/'+r['matrix'] and r['matrix_sha256']==v['sha256']
            assert r['protocol']==EVAL and r['protocol']['verl_format'] is True
            out[s,m]=r
    return out

def config(text,s,m):
    # Exact scalar subset of the pinned YAML. Never execute or resolve tags.
    table={}
    for line in text.splitlines():
        if not line.rstrip().endswith(':') and ':' in line:
            k,v=line.strip().removeprefix('- ').split(':',1)
            table.setdefault(k,[]).append(v.strip())
    assert table['name']==['t1',s,'positive_random' if m=='R' else 'positive_top1_random_order']
    keys='model_id model_revision data_path data_sha256 shuffle_train seed epochs value schedule warmup_ratio max_length global_batch bsz grad_accum save_steps dense_save_steps sparse_save_interval'.split()
    result=dict(student=s,group=m,selection=table['name'][2],screen='one_correct_per_solvable_prompt_design')
    for k in keys:
        result[k],=table[k]
    assert table['method']==['sft'] and result['data_path']=='data/math/t1/'+result['selection']+'.jsonl'
    assert all(result[k]==v for k,v in dict(seed='42',epochs='2',global_batch='256',shuffle_train='true',
                sparse_save_interval='5' if m=='T' else '25').items())
    for k in ('bf16','use_flash_attn2','loss_type','lora_sft','keep_only_latest_optimizer'):
        result[k]=table.get(k,['NA'])[0]
    return result

def metadata():
    docs=read('docs/RESULTS.md').decode()
    assert all(m in docs for m in METHOD.values())
    reg=registry()
    cfg=[config(read(f).decode(),ST[i//2],'RT'[i%2]) for i,f in enumerate(list(whitelist())[2:10])]
    for a,b in zip(cfg[::2],cfg[1::2]):
        for k in ('model_id','model_revision','max_length','value','schedule','warmup_ratio','save_steps','dense_save_steps'):
            assert a[k]==b[k]
        assert a['data_sha256']!=b['data_sha256']
    return reg,cfg

def decode(data):
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
        plain=gz.read(4194305)
    assert len(plain)<=4194304
    return json.loads(plain)

def index(obj,s,m,n):
    for k,v in [('student',s),('method',METHOD[m]),('benchmark','GSM8K'),('teacher','T1')]:
        if k in obj:
            assert obj[k]==v
    if 'protocol' in obj:
        assert obj['protocol']==EVAL
    ids,vals=obj['task_ids'],obj['correct']
    assert isinstance(ids,list) and isinstance(vals,list) and len(ids)==len(vals)==n
    assert all(type(q)==str for q in ids) and len(set(ids))==n
    assert all(type(c)==str and re.fullmatch('[01]{8}',c) for c in vals)
    return dict(zip(ids,vals,strict=True))

def join(tables):
    keys=set(tables[ST[0],'T'])
    assert set(tables)=={(s,m) for s in ST for m in METHOD}
    assert all(set(tab)==keys for tab in tables.values())
    rows=[]
    for q in keys:
        row=[]
        for s in ST:
            a,b=[tables[s,m][q] for m in METHOD]
            row.extend((a.count('1'),b.count('1'),sum(i==j=='1' for i,j in zip(a,b,strict=True))))
        rows.append(tuple(row))
    return sorted(rows)

def measures(s,m,table,*reported):
    n=len(table)
    totals=[col.count('1') for col in zip(*table.values(),strict=True)]
    rates=[a/n for a in totals]
    sd=statistics.stdev(rates)
    metrics=dict(accuracy_mean=sum(totals)/(8*n),accuracy_std=sd,accuracy_stderr=sd/math.sqrt(8),
                 num_examples=n,num_repeats=8,per_repeat_accuracy=rates)
    rows=[]
    for k in (1,2,4,8):
        den=math.comb(8,k)*n
        num=den-sum(math.comb(c.count('0'),k) for c in table.values())
        metrics['pass@'+str(k)]=num/den
        rows.append((num,den))
    compare=[]
    for key,value in metrics.items():
        for j,v in enumerate(value if type(value)==list else [value]):
            a,b=[r[key][j] if type(value)==list else r[key] for r in reported]
            assert max(abs(v-a),abs(v-b),abs(a-b))<=1e-10
            num,den=rows[(1,2,4,8).index(int(key[-1]))] if key.startswith('pass@') else ('NA','NA')
            compare.append(dict(student=s,group=m,metric=key,column=j+1 if type(value)==list else 'NA',
                            numerator=num,denominator=den,registry=a,matrix=b,computed=v))
    assert all(len(r['per_repeat_accuracy'])==8 for r in reported)
    return [dict(student=s,group=m,column=j+1,correct=a,n=n) for j,a in enumerate(totals)],compare

def real():
    reg,cfg=metadata()
    tabs,repeat,metrics={},[],[]
    for (s,m),entry in reg.items():
        obj=decode(read('evidence/'+entry['matrix']))
        tab=index(obj,s,m,1319)
        assert not tabs or set(tab)==set(next(iter(tabs.values())))
        tabs[s,m]=tab
        cols,stats=measures(s,m,tab,entry['metrics'],obj['metrics'])
        repeat+=cols
        metrics+=stats
    return join(tabs),cfg,repeat,metrics

if __name__=='__main__':
    print(len(metadata()[0]),'records selected')
