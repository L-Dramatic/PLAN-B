"""One-way 029 pipeline. Use python -B from the project root on the authorized machine."""
import csv,ctypes,datetime,hashlib,json,os,random,subprocess,sys,time,traceback
from pathlib import Path
from decimal import Decimal
import blind,source,measure

LOCAL=Path('.private/029')
OUT=Path('reports/029')
START=1355450.9553277
assert __debug__ and sys.dont_write_bytecode

def prohibit(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.sendto','socket.bind'):
        raise PermissionError('Offline')
sys.addaudithook(prohibit)

def now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()

def guard():
    assert 0<=time.monotonic()-START<9900
    assert all(os.environ[k]=='1' for k in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'])
    mask=ctypes.c_size_t()
    pid=ctypes.c_void_p(-1)
    assert ctypes.windll.kernel32.GetProcessAffinityMask(pid,ctypes.byref(mask),ctypes.byref(ctypes.c_size_t()))
    assert mask.value.bit_count()<=4
    class Info(ctypes.Structure):
        _fields_=[('size',ctypes.c_uint32),('fault',ctypes.c_uint32)]+[(str(i),ctypes.c_size_t) for i in range(8)]
    info=Info()
    info.size=ctypes.sizeof(info)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(pid,ctypes.byref(info),info.size)
    assert getattr(info,'0')<7*1024**3
    return getattr(info,'0')

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def dump(path,data):
    with path.open('xb') as f:
        f.write((json.dumps(data,ensure_ascii=False,indent=2,default=str)+'\n').encode())

def line(f,obj):
    print(json.dumps(obj,ensure_ascii=False,default=str,separators=(',',':')),file=f)

def get(path):
    return json.loads(path.read_bytes())

def snapshot():
    assert digest(OUT/'TASK.md')=='8e75da3b303ba07df166904f30cd78ca7ea545a3a1a0fe8b7ff814687156a151'
    return {p.as_posix():digest(p) for p in [OUT/'TASK.md',OUT/'inputs.json',
            *sorted(Path('src/029').glob('*.py')),*sorted(Path('tests/029').glob('*.py'))]}

def inputs():
    files={}
    for k,(n,d,model) in source.FILES.items():
        assert len(source.raw(k))==n
        files[k]=dict(model=model,size=n,sha256=d,cached=True)
    return dict(revision='eb671551fe76ba6d1323fc169d4bb93b73688e65',dataset='allenai/reward-bench-2-results',
                files=files,external_bytes=0)

def freeze():
    guard()
    meta=inputs()
    result=subprocess.check_output([sys.executable,'-B','tests/029/synthetic.py']).decode().strip()
    assert result.endswith('PASS')
    dump(OUT/'inputs.json',meta)
    config=dict(at=now(),base='2e48a25d82b9a013790c292a8c43f477b16a0455',
                prior='c587691dce871aee0ea611d2f5fef143b7ab25c9',
                prior_manifest='b51ac6a034b886ab7bf03e97323b2be341e383c1c36211a6caf4fa07a3637345',
                python=sys.version.split()[0],synthetic=result,frozen=snapshot(),task='TASK.md v1.0 sections 1-8 binding',
                question='Does P improve designated-answer credit over raw sum R?',
                pairing='Exact partition, stripped prompt, ordered reply bodies. Per-column constant system. '
                'Skip Ties. L order, 1763 rows. Cluster identical user text across partitions.',
                shuffle='Single Python Random(29029), fresh four indices each question, synchronized columns. No other RNG.',
                blind='Two fresh input reads. New content hash join and sorted join. Freeze both winner vectors, '
                'all candidate statistics, mapping and anonymous matrices before label scoring.',
                selectors='R=sum. P=max lexicographic (432p,R), exact 36 relative permutations. '
                'B=max (54b,R), 27 triples. L Q W LQ LW QW. Exact ties retained. Independent 216 permutations. '
                '24 row permutations each. Six column permutations for first 128 and all synthetic matrices.',
                metric='Actual credit 1/k if designated in winners. d=P-R. U and H from positive and negative '
                'parts times 100/N. delta=U-H. SE=100/N sqrt(G/(G-1) sum(Dg-ng*mean(d))^2). '
                'CI +/-1.96 SE and paired question interval. h=p_target-R diagnostic only.',
                diagnostics='TASK section 5, exact fractions. All recoveries capped by original loss or gain. '
                'Separate winner changes with ties vs unique swaps. No removal of repeated answers.',
                stop=['execution failure','U<1','delta<1 or low<=0','positive groups<3 or P<=max(L,Q,W,LQ,LW,QW,B)',
                      'independent review only'],tolerance_pp=1e-8,
                resources=dict(cpu=4,threads=1,memory_GiB=8,disk_GiB=2,seconds=10800,reserve=900,cost=0,
                               network='project Git only'),
                publication='Reviewed original implementation, synthetic tests, assigned task and safe aggregates only.')
    dump(OUT/'protocol.json',config)
    dump(LOCAL/'lock.json',dict(time=now(),sha256=digest(OUT/'protocol.json')))
    print(result,config['at'],get(LOCAL/'lock.json'),flush=True)

def lock():
    guard()
    assert digest(OUT/'protocol.json')==get(LOCAL/'lock.json')['sha256']
    assert get(OUT/'protocol.json')['frozen']==snapshot() and get(OUT/'inputs.json')==inputs()

def prepare(other,orders):
    triples,checks=source.load(other)
    tag='two' if other else 'one'
    with (LOCAL/(tag+'.blind')).open('x') as dst,(LOCAL/(tag+'.mapping')).open('x',encoding='utf8') as mapping:
        for group,order in zip(triples,orders,strict=True):
            inv=[order.index(i) for i in range(4)]
            if other:
                mat=[[group[j][3][idx] for j in range(3)] for idx in order]
            else:
                mat=list(zip(*(t[3] for t in group)))
                mat=[mat[i] for i in order]
            line(dst,mat)
            line(mapping,dict(aligned=group,order=order,inverse=inv,target=0))
    dump(LOCAL/(tag+'.anchors'),checks)
    return checks

def select(tag):
    with (LOCAL/(tag+'.blind')).open() as src,(LOCAL/(tag+'.choices')).open('x') as dst:
        for j,b in enumerate(src):
            mat=tuple(tuple(map(Decimal,r)) for r in json.loads(b))
            assert len(mat)==4 and all(len(r)==3 for r in mat)
            z=blind.primary(mat,j<128) if tag=='one' else blind.independent(mat)
            line(dst,z)
            if j%500==0:
                print(tag,j,guard(),flush=True)
        assert j==1762

def csvout(name,rows):
    with (LOCAL/name).open('x',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def run():
    lock()
    dump(LOCAL/'first.json',dict(at=now()))
    rng=random.Random(29029)
    orders=[]
    for _ in range(1763):
        order=list(range(4))
        rng.shuffle(order)
        orders.append(order)
    checks=prepare(False,orders)
    assert checks==prepare(True,orders)
    dump(LOCAL/'aligned.json',dict(at=now(),**checks))
    print('aligned',checks,flush=True)
    select('one')
    select('two')
    hashes={t+'.'+k:digest(LOCAL/(t+'.'+k)) for t in ['one','two'] for k in ['mapping','blind','choices','anchors']}
    dump(LOCAL/'winners.json',dict(at=now(),files=hashes))
    for path,d in get(LOCAL/'winners.json')['files'].items():
        assert digest(LOCAL/path)==d
    for k in ['mapping','blind','anchors']:
        assert hashes['one.'+k]==hashes['two.'+k]
    lock()
    dump(LOCAL/'score.json',dict(at=now()))
    rows=[]
    prompts={}
    with (LOCAL/'one.mapping').open(encoding='utf8') as mp,(LOCAL/'one.choices').open() as a, \
            (LOCAL/'two.choices').open() as b,(LOCAL/'paired.jsonl').open('x') as dst, \
            (LOCAL/'examples.jsonl').open('x') as examples:
        for i,(m,u,v) in enumerate(zip(mp,a,b,strict=True)):
            q=json.loads(m)
            assert q['target']==0
            item=measure.evaluate(json.loads(u),q['order'],json.loads(v),q['inverse'])
            s,prompt,_=q['aligned'][0][0]
            item.update(idx=i,subset=s,cluster=prompts.setdefault(prompt,len(prompts)))
            for j,key in enumerate('LQW'):
                assert abs(item['s'][key]-measure.F(q['aligned'][j][4]))<=measure.F(1,10**8)
            rows.append(item)
            line(dst,item)
            if item['flags']['changed'] or item['flags']['dominated'] or item['s']['R']!=item['s']['L'] or item['h']:
                line(examples,item)
    out,diag,decision,error=measure.summarize(rows)
    csvout('summary.csv',out)
    csvout('diagnostics.csv',diag)
    csvout('decision.csv',[decision])
    lock()
    size=sum(f.stat().st_size for f in LOCAL.iterdir() if f.is_file())
    assert size<1500*1024**2
    stats=dict(at=now(),wall=time.monotonic()-START,cpu=time.process_time(),peak=guard(),bytes=size,error=error,decision=decision)
    dump(LOCAL/'done.json',stats)
    print(stats)

if __name__=='__main__':
    try:
        {'freeze':freeze,'run':run}[sys.argv[1]]()
    except Exception:
        with (LOCAL/'failure.log').open('a',encoding='utf8') as f:
            print(now(),file=f)
            traceback.print_exc(file=f)
        raise
