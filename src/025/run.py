"""Private run. Only derived tables and verification records may be released."""
from source import *
import csv,subprocess,platform,ctypes,collections
import numpy as np
import audit,model,rebuild

def peak():
    class PMC(ctypes.Structure):
        _fields_=[('cb',ctypes.c_uint32),('faults',ctypes.c_uint32)]+[(f'm{i}',ctypes.c_size_t) for i in range(8)]
    p=PMC()
    p.cb=ctypes.sizeof(p)
    current=ctypes.windll.kernel32.GetCurrentProcess
    current.restype=ctypes.c_void_p
    assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(current()),ctypes.byref(p),p.cb)
    return p.m0

def snapshot():
    return {f.as_posix():sha(f.read_bytes()) for f in [R/'TASK.md',*sorted(Path('src/025').glob('*.py')),
                                                        *sorted(Path('tests/025').glob('*.py'))]}

def freeze():
    guard()
    tests=json.loads((P/'tests.json').read_bytes())
    assert tests['passed'] and tests['version']==snapshot()
    assert not any(x['action']=='start' and x['file'].endswith('.gz') for x in events())
    assert not (R/'protocol.json').exists()
    rev=subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()
    assert rev=='5ef157f2cf252d537396cd74c0b065ce4bf348c2'
    protocol=dict(version='025 v1.0',base=rev,prior='439c7186027c9858609124ab9a0f0342905270fc',
                  prior_blob_and_copy=json.loads((P/'previous.json').read_bytes()),frozen=snapshot(),start=START,at=now(),
                  repo='vashistht/rollout_reuse',revision=REV,whitelist=whitelist(),evaluation=EVAL,students=ST,
                  arms=METHOD,scope='T1 GSM8K, selected checkpoints only, exploratory secondary analysis',
                  join='1319 exact string IDs x 4 paired students x T,R x 8 binary columns. No imputation.',
                  estimand='h=1-C(8-c,k)/C(8,k); k=1,2,4,8. 100*mean(T-R) by problem then equal students.',
                  reference='P(u|t) proportional to C(8,u)C(8,t-u)exp(beta*u), t=x+y, fit E sum u=sum x separately [-40,40].',
                  main='D=equal mean of B8-delta8 in pp; endpoints degenerate, t only 0/16 unidentified, block degenerate full.',
                  sensitivity='same-column overlap b; pi=sum(x-b)/sum(t-2b); b=0,d>0 use pi^d-(1-pi)^d, else 0. Full only.',
                  bootstrap='lexicographic 4 triples x,y,b; PCG64 25025 int64 (10000,1319), full rows; refit, ranks 250 and 9750 one-based',
                  gates=['1 execution fault','2 D<0.50','3 D low<=0','4 positive students<3 or any leave<=0 or pair<=0','5 internal screen only'],
                  tolerance='counts exact, frequencies and mean balance 1e-10, pp 1e-8. Higher precision before decision if within 1e-8.',
                  limits=dict(seconds=10800,logical=4,threads=1,memoryGiB=8,diskGiB=1,externalMiB=8,CNY=0),
                  release='original code, task, audit and aggregate tables only. Sorted 12 integer counts with multiplicity. No raw records.',
                  tests=tests,authoritative='TASK.md sections 1-6 including all formulas and gates')
    dump(R/'protocol.json',protocol)
    with (P/'freeze.sha256').open('x') as fp:
        fp.write(sha((R/'protocol.json').read_bytes()))
    print(protocol['at'],sha((R/'protocol.json').read_bytes()))

def separate_raw():
    # Reconnect using ordered streams. Recompute overlap with bit arithmetic.
    streams=[]
    for f,v in whitelist().items():
        if 'student' not in v:
            continue
        obj=audit.decode(read(f))
        pairs=sorted(zip(obj['task_ids'],map(lambda s:int(s,2),obj['correct']),strict=True))
        streams.append(pairs)
    output=[]
    for aligned in zip(*streams,strict=True):
        keys,values=zip(*aligned)
        assert len(set(keys))==1
        record=[]
        for i,j in zip(values[::2],values[1::2]):
            record.extend((i.bit_count(),j.bit_count(),(i&j).bit_count()))
        output.append(tuple(record))
    return sorted(output)

def write_tables(tables):
    manifest={}
    for k,data in tables.items():
        file=R/(k+'.csv')
        with file.open('x',encoding='utf8',newline='') as out:
            w=csv.DictWriter(out,list(data[0]),lineterminator='\n')
            w.writeheader()
            w.writerows(data)
        manifest[file.name]=dict(sha256=sha(file.read_bytes()),rows=len(data),bytes=file.stat().st_size)
    dump(R/'manifest.json',manifest)

def anchors(summary):
    for r,dx,dc in zip(summary,[139,433,329,-9],[10,24,2,-4]):
        assert (r['correct_T']-r['correct_R'],r['covered_T']-r['covered_R'])==(dx,dc)
    for k,v in zip(model.K,[2.11334,1.41341,.94633,.60652]):
        assert abs(summary[-1]['delta'+str(k)]-v)<.00001

def execute():
    guard()
    lock()
    assert not (R/'manifest.json').exists()
    start=time.time()
    data,cfg,cols,metrics=audit.real()
    other=separate_raw()
    assert data==other and len(data)==1319
    print('Raw joins agree',now(),flush=True)
    a=np.array(data,dtype=np.int64)
    tables=model.full(a)
    anchors(tables['summary'])
    # Independent raw reconstruction before resampling.
    rebuild.verify_fit(np.array(other),tables['summary'],tables['strata'],tables['diagnostics'],tables['joint'])
    names=[k+str(i) for i in range(4) for k in 'xyb']
    paired=[dict(zip(names+['frequency'],[*row,num])) for row,num in collections.Counter(data).items()]
    tables.update(configs=cfg,paired_counts=paired,repeat=cols,metrics=metrics)
    boot,idx=model.samples(a)
    tables['bootstrap']=boot
    tables['intervals'],tables['decision']=model.decide(tables['summary'],boot)
    result=rebuild.verify(np.array(other),tables,idx)
    guard()
    write_tables(tables)
    ev=events()
    assert len({x['file'] for x in ev if x['action']=='verified'})==18
    dump(R/'inputs.json',dict(protocol=sha((R/'protocol.json').read_bytes()),revision=REV,events=ev,
            first_matrix=next(x['at'] for x in ev if x['action']=='start' and x['file'].endswith('.gz')),
            notes='Explicit reader events only; not an OS audit. Reject probes synthetic. Git excluded.'))
    dump(P/'result.json',dict(start=start,end=now(),wall=time.time()-start,cpu=time.process_time(),peak_bytes=peak(),
            verification=result,columns=len(cols),author_error=max(max(abs(r['computed']-r[k]) for k in ('matrix','registry')) for r in metrics),
            edge_counts=dict(collections.Counter(str(b['edge_'+str(i)]) for b in boot for i in range(4))),
            max_abs_residual=float(max(abs(b['residual_'+str(i)]) for b in boot for i in range(4)))))
    print(result,peak(),now())

if __name__=='__main__':
    {'freeze':freeze,'execute':execute}[sys.argv[1]]()
