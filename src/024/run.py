"""Run in order. Real cache files only opened by the appropriate stage."""
from common import *
import platform,re,traceback

def preflight():
    prev='e5b1af1419288ef3490572bc985f4d78fc7a6a9d'
    assert sp.check_output(['git','rev-parse','HEAD']).decode().strip()==BASE
    assert sha(R/'TASK.md')=='87e8433f30552ebc92aafdae32bd98da12b15940bddcd707413d37b432e1e4f1'
    pins=dict(re.findall(r'\| `([a-zA-Z.]+)` \| `([0-9a-f]{64})`',(R/'TASK.md').read_text('utf8')))
    assert len(pins)==7
    old=Path('reports/023')
    for k,v in pins.items():
        obj=sp.check_output(['git','show',prev+':reports/023/'+k])
        assert hashlib.sha256(obj).hexdigest()==v==sha(old/k)
    prot=read(old/'protocol.json')
    data=read(old/'inputs.json')
    assert prot['revision']==data['revision']==REV and prot['upstream']==data['code']==GIT
    inputs=prot['inputs']
    found={r['path'][8:]:r for r in data['files']}
    assert len(data['files'])==243 and set(inputs)==set(found)==set(A+B)
    for i,k in enumerate(A+B,1):
        p=inputs[k]
        assert all(p[field]==v for field,v in found[k].items())
        assert p['path']=='math/t1/'+k and p['actual']==p['sha256'] and p['size']==p['bytes']
        n=(1023 if i in [23,26,106,213] else 1013 if i==53 else 1015 if i==55 else 1024) if i<=234 else (139923 if k in SCORE else 10897)
        assert p['observed']==p.get('rows',n)==n
    assert [sum(inputs[k]['size'] for k in group) for group in [A[:-1],A[-1:],SCORE,GOLD]]==[691385400,31621190,80439582,122686488]
    return pins,inputs

def freeze():
    import numpy as np
    sys.path.insert(0,'tests/024')
    import synthetic
    assert not (R/'protocol.json').exists()
    pins,inputs=preflight()
    evidence=synthetic.tests()
    files=[R/'TASK.md',*sorted(Path('src/024').glob('*.py')),Path('tests/024/synthetic.py')]
    cfg=dict(round='PLAN-B 024 v1.0',start=START.isoformat(),at=now(),base=BASE,
        prior=pins,prior_object_and_copy_match=True,revision=REV,upstream=GIT,inputs=inputs,
        frozen={p.as_posix():sha(p) for p in files},tests=evidence,students=STUDENTS,
        limits=dict(cpu=4,numeric_threads=1,RAM_GiB=8,new_disk_GiB=3,seconds=10800,reserve=1200,external_except_project_git=0,fee_CNY=0),
        environment=dict(python=platform.python_version(),numpy=np.__version__,system=platform.system()),
        commands=['python -B src/024/run.py '+s for s in STAGES],
        authority='TASK v1.0 binding. 023 verdict 5 maintained. Only 024, local T1. C internal primary, V previously seen direction only. No T2, remaining 345 or old policies.',
        A='Stable teacher order by mean descending then numeric step then physical ordinal. Fraction of binary64 before subtraction. PLAN-B-022-v1|q SHA256 big endian mod 3 zero C. PLAN-B-024-block-v1|q SHA256 sorted chunks of 64 within domain, include tails. Within domain n>=4 quartiles by d2,h. IDs independent secrets.token_hex(12). Freeze pure and fixed actions.',
        B='Scores FIFO plus occurrence pass. Each plan in fresh JSON-only interpreter. Strict S2>S1 bit only to P24 and Flip. Gap only absolute difference. Pure T1ref, T2ref, Hash (PLAN-B-024-control-v1|q). TASK 4 ascending G4,h vs descending G3,h. Strict inequality. Charge c4<=c3 per pair or reject without rematch. All plans locked before any extra release.',
        selection='Singleton free, n=2 both, n=3 three, otherwise 2/3/4 within batch. Charge prompt_length+response_length per permitted row. Each prefix independently charged, no repeat on paid first two. Earliest score-file order on ties. Seal before official evaluation. Full diagnostic only in C stage.',
        C='Official GRAPE check then independent action, scoring and cost checks. Exact output and row, near .005, float64 regret fsum 1e-10. X non-diagonal average of three borrowed plans with target prefix. No student score pooling.',
        inference='TASK 5. N all solved 3670/7227, four students per question. C P24 minus K3, best overall K3 T1ref T2ref Flip Gap Hash and X. PCG64(24024) sorted random batch_id in C, 10000 int64 replacement draws, denominator actual size, reselect F. Ranks 250 and 9750. Exact counts. Relaxed bound per batch/student verified by DP.',
        gate='First hit. Integrity block. Support C switches <147 or V zero before extra release, C relaxed gain <1. Delta C <1 or lower<=0 or fewer than three improve or V<=0. Fewer than three nonworse C or any J>1.10*K3 either domain. Gamma C<.50 or lower<=0 or V<0. I C or lower or V <=0. Internal screen only. Stop 024.',
        output='TASK 6 anonymous locked plans, grouped ranks, paired losses and changes, aggregate cost (mask proxy for batches below 32), examples by net pair J change, diagnostics, all draws. Absolute scores, lengths, identifiers, sequences, mappings and logs private.')
    save(R/'protocol.json',cfg)
    for p in files+[R/'protocol.json']:
        put(P/'snapshot'/p.name,p.read_bytes())
    lock('freeze',['snapshot/'+p.name for p in files+[R/'protocol.json']])
    print(evidence)

def execute(stage):
    if stage=='freeze':
        freeze()
    elif stage=='A':
        import teacher
        teacher.run()
    elif stage.startswith('B'):
        import service
        service.serve(int(stage[1]))
    elif stage=='plans':
        import service
        service.seal_plans()
        if not read(P/'plans.json')['support']:
            import metrics
            csvout(R/'decision.csv',[dict(stage=2)])
            metrics.finalize('plans')
    elif stage=='select':
        import service
        service.select()
    elif stage=='C':
        import service
        service.evaluate()
    elif stage=='results':
        import metrics
        metrics.run()
    elif stage=='rebuild':
        guard('results')
        import rebuild
        rebuild.audit()
        lock('rebuild',[],'results')

if __name__=='__main__':
    budget()
    stage=sys.argv[1]
    assert stage in STAGES
    assert not (P/(stage+'.lock.json')).exists()
    start=now()
    tic=time.perf_counter()
    state='failed'
    try:
        assert all(os.environ[k]=='1' for k in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'])
        execute(stage)
        budget()
        state='ok'
    except BaseException:
        with (P/'failure.log').open('a',encoding='utf8') as f:
            f.write(stage+' '+now()+'\n')
            traceback.print_exc(file=f)
        raise
    finally:
        log(P/'meter.jsonl',dict(stage=stage,start=start,status=state,seconds=time.perf_counter()-tic,
            cpu=time.process_time(),peak=peak(),disk=disk(),elapsed=elapsed()))
