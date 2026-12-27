"""Single-use, ordered phases. Run from project root, four-core affinity."""
from common import *
import shutil,platform,re,traceback

def freeze():
    import numpy as np
    sys.path.insert(0,'tests/023')
    from synthetic import test
    assert not (R/'protocol.json').exists()
    expected='15efb8273b6df4af281fe62aa1f565348b9c64061badd97618a1aeeb653dab43'
    assert sha(R/'TASK.md')==expected
    pins=dict(re.findall(r'\| `([a-zA-Z.]+)` \| `([0-9a-f]{64})`',(R/'TASK.md').read_text('utf8')))
    assert len(pins)==7
    # 022 public digest verification at preflight. No old student-derived table in allocation.
    old=Path('reports/022')
    for k in ['protocol.json','inputs.json']:
        assert sha(old/k)==pins[k]
    orig=read(old/'protocol.json')
    meta=read(old/'inputs.json')
    assert orig['revision']==meta['revision']==REV and orig['code_revision']==meta['code']==GIT
    inputs={v['path'].removeprefix('math/t1/'):v for v in meta['files']}
    assert set(inputs)==set(orig['manifest'])==set(A+B) and len(meta['files'])==243
    for i,k in enumerate(A+B,1):
        p=inputs[k]
        assert all(p[name]==v for name,v in orig['manifest'][k].items())
        assert p['path']=='math/t1/'+k and p['actual']==p['sha256'] and p['size']==p['bytes']
        n=(1023 if i in [23,26,106,213] else 1013 if i==53 else 1015 if i==55 else 1024) if i<=234 else (139923 if k.startswith('grape/scores/') else 10897)
        assert p['observed']==p.get('rows',n)==n
    assert [sum(inputs[k]['size'] for k in group) for group in [A[:-1],A[-1:],B[::2],B[1::2]]]==[691385400,31621190,80439582,122686488]
    tests=test()
    files=[R/'TASK.md',*sorted(Path('src/023').glob('*.py')),Path('tests/023/synthetic.py')]
    cfg=dict(round='PLAN-B 023 v1.0',start=START.isoformat(),at=now(),base=BASE,prior=pins,revision=REV,upstream=GIT,
        inputs=inputs,frozen={p.as_posix():sha(p) for p in files},tests=tests,students=STUDENTS,
        limits=dict(cpu=4,numeric_threads=1,RAM_GiB=8,new_disk_GiB=3,seconds=10800,reserve=1200,external_except_project_git=0,fee_CNY=0),
        environment=dict(python=platform.python_version(),numpy=np.__version__,system=platform.system()),
        commands=['python -B src/023/run.py '+s for s in STAGES],
        authority='TASK v1.0 all sections binding. 022 verdict 4 maintained. First authorized evaluation of fixed 023 policies in C. No reevaluation of 022 in C. V seen, directional only. No T2 or remaining 345.',
        stages='A teacher-only before B. Rebuild from raw whitelist stable T desc, numeric step and physical order. Ties of d2 use h. Exact Fraction of each binary64. Original split PLAN-B-022-v1|q, SHA256 big endian mod 3 zero C. IDs independent secrets.token_hex(12). History isolated once Random(42) before B.',
        actions='TASK 3. n>=4 extremes paired within domain. E strict d2 and cost34<=cost12. P23 strict d4(a)<d2(b). D all eligible, Dm m by descending d2 gap then hashes. U exact m/e. Singletons free. R zero. K2,K4,K8,Full clipped. Rows plus sum teacher prompt_length+response_length. No reuse.',
        scoring='TASK 4-5. Masked prefix only, student max mean then earliest score file position. k0 teacher top. Full output equality. J regret float64 fsum tolerance 1e-10. Exact, strict, near .005. No cross-student averaging of J. 4 students per question, equally weighted questions. C delta P23-K2, gamma vs best K2 D Dm U.',
        diagnostics='TASK 5.1. Marginal bands n, both, d2 quartile. Pair gains, harms, disagreement, shared arbitrary / exact m and individual cap. Shared final vote curve. Examples extreme positive and negative w in E per domain then pair_id.',
        interval='C only PCG64(23023), 10000 draws. Sorted pairs including rejected then sorted singles, int64 same-size replacement, fixed actions and U. Reselect F each draw, ranks 250 and 9750.',
        gate='TASK 6 first hit: integrity failure, support 100*mC<NC or mV=0, either C cap<1, deltaC<1 or lower<=0 or pos<3 or deltaV<=0, nonworse<3 or any Jp>1.10J2, gammaC<.5 or lower<=0 or gammaV<0, screening only. Stop 023.',
        output='TASK 8. Anonymous action and pair tables, ranks grouped, equality classes, losses, controls, cost aggregates, raw data and mapping private. Public reconstruction after merge.')
    save(R/'protocol.json',cfg)
    for p in files+[R/'protocol.json']:
        put(P/'snapshot'/p.name,p.read_bytes())
    lock('freeze',['snapshot/'+p.name for p in files+[R/'protocol.json']])
    print(tests)

def execute(name):
    if name=='freeze':
        freeze()
    elif name=='allocate':
        import allocate
        allocate.run()
    elif name=='history':
        import history
        history.run()
    elif name.startswith('B'):
        import score
        score.run(int(name[1]))
    elif name=='results':
        import results
        results.run()
    elif name=='rebuild':
        guard('result')
        import rebuild
        rebuild.audit()
        lock('rebuild',[],'result')

if __name__=='__main__':
    budget()
    stage=sys.argv[1]
    assert stage in STAGES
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
