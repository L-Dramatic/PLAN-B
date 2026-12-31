"""Sequential, single-use supervised stages. No legacy entry points."""
from core import *
import ctypes,subprocess,runpy,faulthandler

def monitor(handle):
    class Info(ctypes.Structure):
        _fields_=[('size',ctypes.c_uint32),('fault',ctypes.c_uint32)]+[(f'm{i}',ctypes.c_size_t) for i in range(8)]
    q=Info()
    q.size=ctypes.sizeof(q)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(handle,ctypes.byref(q),q.size)
    times=[ctypes.c_uint64() for _ in range(4)]
    assert ctypes.windll.kernel32.GetProcessTimes(handle,*[ctypes.byref(t) for t in times])
    return q.m0,q.m7,(times[2].value+times[3].value)/1e7

def env():
    assert __debug__ and sys.dont_write_bytecode
    assert os.environ['CUDA_VISIBLE_DEVICES']=='-1' and os.environ['PYTHONHASHSEED']=='39039'
    assert all(os.environ[k]=='1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','RAYON_NUM_THREADS','ARROW_IO_THREADS'))
    mask=ctypes.c_size_t()
    assert ctypes.windll.kernel32.GetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.byref(mask),ctypes.byref(ctypes.c_size_t()))
    assert 1<=mask.value.bit_count()<=4
    return dict(python=sys.version.split()[0],unicode=unicodedata.unidata_version,affinity=mask.value,threads=1,hash_seed=39039,cuda=-1)

def freeze():
    import pyarrow as pa
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    steps=read(P/'test.receipt')
    assert steps['exit']==0 and (P/'test.log').read_text().startswith('PASS')
    assert not (P/'first.json').exists()
    assert sha(R/'TASK.md')=='f34d547ba08baff92af2025639829295c447176ef653a7dbf8a1605c43343640'
    obj=dict(version='039 v1.0',base='119855667e3079f6036df9f3604a6b3004952204',at=now(),env=env(),arrow=pa.__version__,frozen=snapshot(),
        tested=steps['code'],git_objects={'033':[42,18],'037':[39,16],'038':[40,16]},
        scope='Repeatedly viewed RPR train only. Prior 038 and estimated subgroup bounds known. No new data, models or rule changes.',
        limits=dict(seconds=7200,reserve=1200,processing=600,memory_GiB=4,disk_MiB=512,cost=0,cores=4,network='project Git only'),
        order=STAGES,inputs='Pinned 033 map and 032 Parquet. Seven columns, Arrow take 1024 authorized physical indices before Python conversion. 7168 original hashes and normalized question and answer pair.',
        split='plan-b-035-v1| plus key bytes SHA256 rank //256. Four fixed folds. Exact 421 near and 603 remaining.',
        words='NFKC then casefold then Unicode alphanumeric runs excluding underscore. Distinct sets. Dice=2|intersection|/(|U|+|V|), both empty zero.',
        views='A answer minus prompt words, A0 unmasked answers, K standards minus prompt, K0 standards minus union of prompt and both answers. Same mask on scenario. Only A primary.',
        blind='Condition, map order, x then y, slot 0 then 1. Single Random(39039) shuffle. Anonymous pairs only. Merge vs set, integers vs Fraction. Seal all 16384 before undo.',
        statistics='z=sign(gx-gy), w=strict double correct minus double reverse. Net per 1024 or 256 including ties. z,w,z-w and paired A-A0 and K-K0 z. D=100s/n, SE=100 sqrt((q-s*s/n)/(n*(n-1))), Q=D +/-1.96 SE. Squared rational boundary.',
        decision=['any failure blocks and stops','A z >=10pp and lower>0 with 3+ positive folds','A z <=-10pp and upper<0 with 3+ negative folds','otherwise stop lexical extensions'],
        after_main='Only after frozen prediction, tables and temporary decision open 038 gaps, match six heads, reconstruct groups, JL, K to B two-way bridge and predefined cross-tabs per TASK section 6. No extra tests or selection.',
        publish='Original implementation and anonymous aggregate only, no row data. Stop at 039.')
    assert obj['tested']==sig(snapshot())
    write(R/'protocol.json',obj)
    seal('freeze',[])

def release():
    for stage in ('build','predict','main','history'):
        verify(stage)
    for stage in ('main','history'):
        for f in read(P/(stage+'.lock'))['files']:
            if f.endswith('.csv'):
                with (R/f).open('xb') as out:
                    out.write((P/f).read_bytes())
    import public
    first=public.audit()
    assert first==int(csvread(P/'decision.csv')[0]['first'])
    write(P/'release.lock',dict(at=now(),files={f.name:sha(f) for f in R.glob('*.csv')}))

def worker(stage):
    env()
    if stage=='preflight':
        write(R/'inputs.json',pins())
    elif stage=='test':
        runpy.run_path('tests/039/synthetic.py',run_name='__main__')
    elif stage=='freeze':
        freeze()
        lock()
    else:
        lock()
        if stage=='release':
            release()
        else:
            __import__({'main':'stats'}.get(stage,stage)).run()
        lock()

def used():
    return sum(f.stat().st_size for d in (P,R,Path('src/039'),Path('tests/039')) for f in d.rglob('*') if f.is_file())
def elapsed():
    return time.monotonic()-read(P/'clock.json')['monotonic']
def supervise(stage):
    env()
    previous=[read(P/(s+'.receipt')) for s in STAGES if (P/(s+'.receipt')).exists()]
    require_order(stage,previous)
    start=now()
    t=time.monotonic()
    before=sum(x['wall'] for x in previous)
    assert elapsed()<6000 and before<600
    if previous:
        assert previous[-1]['output']==sha(Path(previous[-1]['artifact']))
    file=P/(stage+'.log')
    limit=''
    with file.open('xb') as log:
        proc=subprocess.Popen([sys.executable,'-B','-u',__file__,'worker',stage],stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        peak=cpu=0
        while True:
            rc=proc.poll()
            rss,commit,c=monitor(ctypes.c_void_p(int(proc._handle)))
            peak=max(peak,rss,commit)
            cpu=max(cpu,c)
            parent=max(monitor(ctypes.c_void_p(-1))[:2])
            if rc is not None:
                break
            if peak+parent>=4*1024**3 or before+time.monotonic()-t>=600 or elapsed()>=6000 or used()>=512*1024**2:
                limit='budget'
                proc.kill()
            time.sleep(.08)
    target={'preflight':R/'inputs.json','test':file}.get(stage,P/(stage+'.lock'))
    r=dict(stage=stage,start=start,end=now(),exit=rc,limit=limit,wall=time.monotonic()-t,cpu=cpu,peak=peak,
        parent_peak=parent,elapsed=elapsed(),bytes=used(),code=sig(snapshot()),log=sha(file),artifact=target.as_posix(),
        previous=sig(previous[-1]) if previous else '',output=sha(target) if target.exists() else '',
        access=sha(P/(stage+'.access')) if (P/(stage+'.access')).exists() else '')
    write(P/(stage+'.receipt'),r)
    print(stage,rc,round(r['wall'],3),peak,limit,flush=True)
    assert not limit and rc==0 and r['output'] and r['access'] and peak+parent<4*1024**3
    assert r['bytes']<512*1024**2 and before+r['wall']<600 and r['elapsed']<6000

if __name__=='__main__':
    if sys.argv[1]=='worker':
        faulthandler.enable()
        stage=sys.argv[2]
        events=access(stage)
        try:
            worker(stage)
        finally:
            write(P/(stage+'.access'),events)
    else:
        for stage in sys.argv[1:]:
            supervise(stage)
