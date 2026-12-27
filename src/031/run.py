"""One-shot private 031 entry. Windows resource guards and offline gates."""
import sys,os,ctypes,subprocess,time,datetime,json,hashlib,traceback,csv
from pathlib import Path
from fractions import Fraction as F
import primary as p
import audit,tables

P=Path('.private/031')
OLD=Path('.private/030')
R=Path('reports/031')
PUBLIC=Path('reports/030')
ALLOWED={'mapping.json':'samples.lock','scores.jsonl':'forward.lock','groups_scored.json':'analysis.lock'}
BASE='6978cdc239843e31acd56bdf81d203452675362a'
PREV='33a1a508ecbd3100aa5be590915fb892148b9196'
TASK='e11df4caeb8ff1ada2f00006801bb63f1bbc1404ad2de88f6c0da8ccb04d543c'
MANIFEST='002b7302f8eff30274354c05ca26b19f773121dc2ddf46bf9006c861b5ebb407'

def offline(event,args):
    if event.startswith('socket.'):
        raise PermissionError('offline')
sys.addaudithook(offline)

def now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()

def write(file,obj):
    with file.open('xb') as out:
        out.write((json.dumps(obj,default=str,indent=2,ensure_ascii=False)+'\n').encode())

def get(file):
    return json.loads(file.read_bytes())

def sha(b):
    return hashlib.sha256(b).hexdigest()

def digest(f):
    return sha(f.read_bytes())

def snapshot():
    assert digest(R/'TASK.md')==TASK
    return {x.as_posix():digest(x) for x in [R/'TASK.md',*sorted(Path('src/031').glob('*.py')),
                                            *sorted(Path('tests/031').glob('*.py'))]}

def public_inputs():
    mf=PUBLIC/'manifest.json'
    assert digest(mf)==MANIFEST
    files=get(mf)['files']
    old=get(PUBLIC/'protocol.json')['frozen']
    assert len(files)==20 and len(old)==12 and old.items()<=files.items()
    for file,h in files.items():
        assert digest(Path(file))==h
    return dict(manifest=MANIFEST,files=files,frozen_count=len(old))

def measure():
    start=get(P/'clock.json')['monotonic']
    duration=time.monotonic()-start
    assert 0<=duration<4500
    handle=ctypes.c_void_p(-1)
    mask=ctypes.c_size_t()
    assert ctypes.windll.kernel32.GetProcessAffinityMask(handle,ctypes.byref(mask),ctypes.byref(ctypes.c_size_t()))
    cores=mask.value.bit_count()
    assert 0<cores<=4
    class Info(ctypes.Structure):
        _fields_=[('size',ctypes.c_uint32),('faults',ctypes.c_uint32)]+[(str(i),ctypes.c_size_t) for i in range(8)]
    mem=Info()
    mem.size=ctypes.sizeof(mem)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(handle,ctypes.byref(mem),mem.size)
    peak,commit=getattr(mem,'0'),getattr(mem,'7')
    size=sum(x.stat().st_size for d in (P,R,Path('tests/031'),Path('src/031')) for x in d.rglob('*') if x.is_file())
    assert max(peak,commit)<4*2**30 and size<512*2**20
    return dict(at=now(),elapsed_s=duration,CPU_s=time.process_time(),cores=cores,peak_WS=peak,
                peak_commit=commit,bytes=size)

def freeze():
    assert not (P/'first.json').exists()
    tests=subprocess.check_output([sys.executable,'-B','tests/031/synthetic.py']).decode().strip()
    assert tests.endswith('synthetic PASS')
    protocol=dict(base=BASE,prior=PREV,at=now(),frozen=snapshot(),public_inputs=public_inputs(),
        execution='TASK.md v1.0 sections 1-7 binding. Post hoc on known 030. No seed or stochastic operations.',
        known='A 56.124797%, C 58.882060%, +2.757263 pp, 347 corrections, 320 harms. Stop 3 unchanged.',
        synthetic=tests,private=dict(locks=ALLOWED,protocol='lock.json',unused='predicted.json and predictions.lock'),
        layout='160 groups, 1161 positions, 4644 rows. order[j]=i, inverse[i]=j, original_lengths[i]. '
               'Exact binary A,G at start+4j,+1. Skip V,E. All positions. Lock both score sets and relations before edges.',
        rules='C=A-G. D=A-t where t assigns ordered within-question G to length ranks with tie block means. '
              'B=A-beta*length. Leave one question out ratio of sums of within-question population covariance '
              'and variance, zero denominator -> 0. No other fits. No labels for scores.',
        audit='Independent inverse, rank counts, pair differences, direct exclusion, cached A/G/C margins, '
              'credits and 030 anchor first. Exact rationals. SE and limits <=1e-8 pp error.',
        diagnostics='Chosen first. Unique directed edges, no completion. Half credit for ties. Flip iff same signs '
              'and abs(G gap)>abs(A gap). S/L/T from C pick relative to A. Six count/weight cells, '
              '100/(160*m), unchanged, short shift, three pp columns and six cross moments, L+T. '
              'Matched shorter/longer preferred intersection >=117, equal layers and long selection. CA/CD/CB.',
        comparisons='CD primary, CB DA BA CA. Right to left 3x3. Equal questions. Paired SE on question means '
              'and +/-1.96 SE descriptive, no SE or CI for B.',
        decisions='Block on conflict. Report LT>0, CD>0, CB>0 separately, CD interval and matched signs. '
              'All outcomes stop at 031, no new method decision.',
        limits=dict(CPU=4,RAM_GiB=4,disk_MiB=512,wall_s=5400,reserve_s=900,downloads=0,model_calls=0,GPU=0,CNY=0),
        publication='Original sources, task, tests, reviewed non-identifying aggregates only. No IDs or row-level releases.')
    write(R/'protocol.json',protocol)
    receipt=dict(at=now(),sha256=digest(R/'protocol.json'))
    write(P/'freeze.json',receipt)
    print(tests,receipt)

def verify():
    assert digest(R/'protocol.json')==get(P/'freeze.json')['sha256']
    cfg=get(R/'protocol.json')
    assert snapshot()==cfg['frozen'] and public_inputs()==cfg['public_inputs']

def private(name):
    assert name in set(ALLOWED)|set(ALLOWED.values())|{'lock.json'}
    f=OLD/name
    assert f.resolve()==Path.cwd()/f and f.is_file(),name
    return f.read_bytes()

def locked(name):
    key=ALLOWED[name]
    b=private(key)
    lock=json.loads(b)
    data=private(name)
    assert sha(data)==lock['files'][name],name
    write(P/(name+'.receipt'),dict(at=now(),input_sha=sha(data),lock=key,lock_sha=sha(b),sealed=lock['at']))
    return data

def blind():
    verify()
    write(P/'first.json',dict(at=now()))
    prior=private('lock.json')
    assert json.loads(prior)['sha256']==digest(PUBLIC/'protocol.json')==get(PUBLIC/'checks.json')['protocol_sha256']
    write(P/'previous.json',dict(lock_sha=sha(prior),previous=json.loads(prior)))
    layout=json.loads(locked('mapping.json'))
    records=[json.loads(line) for line in locked('scores.jsonl').splitlines()]
    assert len(layout)==len({m['group'] for m in layout})==160 and len(records)==4644
    pool=p.restore(layout,records)
    second=audit.restore(layout,records)
    assert pool==second and sum(map(len,pool))==1161
    results=p.predict(pool)
    other=audit.predict(second)
    assert results==other
    for name,rows,scores in [('main',pool,results),('independent',second,other)]:
        write(P/(name+'.json'),dict(rows=rows,predictions=scores))
    write(P/'permutations.json',[dict(direct=m['order'],inverse=m['inverse'],start=m['start']) for m in layout])
    items=['main.json','independent.json','permutations.json','mapping.json.receipt','scores.jsonl.receipt','previous.json']
    write(P/'blind.lock',dict(at=now(),files={k:digest(P/k) for k in items}))
    print('sealed',now(),len(pool),sum(map(len,pool)),len(records))

def recover(name):
    z=get(P/(name+'.json'))
    pool=[[(l,F(a),F(g)) for l,a,g in row] for row in z['rows']]
    result=[]
    for item in z['predictions']:
        result.append(dict(item,values=[{k:F(v) for k,v in x.items()} for x in item['values']],
                           beta=F(item['beta']),t=list(map(F,item['t']))))
    return pool,result

def score():
    verify()
    seal=get(P/'blind.lock')
    for k,h in seal['files'].items():
        assert digest(P/k)==h
    pool,main=recover('main')
    other,reverse=recover('independent')
    assert pool==other and main==reverse
    write(P/'open.json',dict(at=now(),blind_sha=digest(P/'blind.lock')))
    cache=json.loads(locked('groups_scored.json'))
    first=[]
    second=[]
    for i,(a,b,x,y,z) in enumerate(zip(pool,other,main,reverse,cache,strict=True)):
        assert i==z['index']
        edges=z['edges']
        first.append(p.evaluate(a,x,[e['pair'] for e in edges]))
        second.append(audit.evaluate(b,y,edges))
        assert first[-1]==second[-1]
        for k in 'AGC':
            assert p.avg([e['credit'][k] for e in first[-1]])==F(z['mean'][k])==F(z['second'][k])
    qs=p.stats(first)
    assert qs==audit.recount(second)
    anchor=tables.restore030(first,qs)
    write(P/'anchor.json',dict(at=now(),**anchor))
    tables_out,arms,err=tables.assemble(qs,first,second)
    write(P/'questions.json',qs)
    write(P/'edges.json',first)
    write(P/'recomputed.json',second)
    write(P/'opposite.json',[(i,e) for i,g in enumerate(first) for e in g if e['d']<0])
    for table,rows in tables_out.items():
        with (P/(table+'.csv')).open('x',encoding='utf8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
    checkpoints=[('freeze','freeze.json'),('first','first.json'),('predictions','blind.lock'),
                 ('open_edges','open.json'),('anchor','anchor.json')]
    times={k:get(P/f)['at'] for k,f in checkpoints}
    assert list(times.values())==sorted(times.values())
    checks=dict(execution_ok=True,protocol_sha=digest(R/'protocol.json'),times=times,
                python=sys.version.split()[0],old_git_entries=20,old_frozen_entries=12,locks_checked=True,
                old=anchor,blind_equality=True,groups=160,positions=1161,records=4644,edges=1777,
                rational_margins_and_credit_checks=1777*5,flip_equivalence=1777,arms=arms,
                zero_denominator=sum(r['zero'] for r in main),max_SE_bound_error_pp=err,
                verified='Two implementations, same locked cache. No re-tokenization, model or external data.',
                CNY=0,model_calls=0,download_bytes=0,GPU=0,stages=get(P/'meter.json')+get(P/'meter_blind.json')+[dict(stage='score',**measure())])
    write(P/'checks.json',checks)
    files=[f for f in P.iterdir() if f.suffix=='.csv' or f.name in ['questions.json','edges.json','recomputed.json',
           'opposite.json','checks.json','groups_scored.json.receipt']]
    write(P/'analysis.lock',dict(at=now(),files={f.name:digest(f) for f in files}))
    print('anchor passed',anchor,'sealed',now())

if __name__=='__main__':
    assert __debug__ and sys.dont_write_bytecode
    stage=sys.argv[1]
    try:
        measure()
        {'freeze':freeze,'blind':blind,'score':score}[stage]()
        result=dict(stage=stage,**measure())
        if stage=='freeze':
            write(P/'meter.json',[result])
        elif stage=='blind':
            write(P/'meter_blind.json',[result])
        write(P/(stage+'.meter'),result)
        print(result)
    except BaseException:
        with (P/'failures.log').open('a',encoding='utf8') as f:
            print(now(),stage,traceback.format_exc(),file=f)
        raise
