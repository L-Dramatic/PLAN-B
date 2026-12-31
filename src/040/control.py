"""Sequential, single-use supervised stages. No legacy entry points."""
from common import *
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
    guard()
    assert os.environ['PYTHONHASHSEED']=='40040'
    assert os.environ['HF_HUB_OFFLINE']==os.environ['TRANSFORMERS_OFFLINE']=='1'

def freeze():
    import pyarrow as pa
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    pre=read(P/'preflight.json')
    assert pre['calls']==10 and pre['tokens']==7744
    assert not (P/'first.json').exists() and (P/'test.log').read_text().startswith('PASS')
    assert sha(R/'TASK.md')=='e56f220a54eccfa315d98a53ee0b9db3b97a021b9525d4b9709e83be80152451'
    snap=snapshot()
    assert all(read(P/(s+'.receipt'))['code']==sig(snap) for s in STAGES[:3])
    text=(R/'TASK.md').read_text('utf8')
    obj=dict(version='040 v1.0',base='aff4981d94cfd8a172f94dffb9f34fc3721c2b0f',at=now(),frozen=snap,arrow=pa.__version__,
        python=sys.version.split()[0],git_objects={'033':[42,18],'038':[40,16],'039':[30,11]},
        preflight=pre,template=text.split('```python')[1].split('```')[0],order=STAGES,seed=40040,
        limits=dict(seconds=14400,reserve=1200,threads=1,cores=4,GPU_GiB=6,memory_GiB=12,disk_GiB=2,
            formal=[8192,12582912],review=[32,49152],toy=[10,7744],cost=0,network='project Git only'),
        inputs='inputs.json, whitelist and timing per frozen TASK sections 3 to 5. No new rows or labels.',
        sampling='035 folds, SHA256(plan-b-040-v1| + key), first 128 eligible per fold. No history. 16 slots, S then K, (++,+-,-+,--), a then b. Random(40040).shuffle once.',
        main='S T = 100*mean(Z) all 512, Z = strict X over Y minus reverse. Exact binary arithmetic. K control. Stress at 4e, e=(1+max|F|)/10000. TASK sections 6 and 7, including all auxiliary moments and SE.',
        pass_rule='D>=10 and 95% descriptive lower strictly positive and >=3 positive folds; G>=52 separate',
        decision=['mandatory failure','not K or not K stress','not S','not S stress','screen only'],
        after_main='033 original F and 039 lexical A only after predictions, tables, provisional decision locked. Stop at 040.')
    write(R/'protocol.json',obj)
    seal('freeze',[])

def worker(stage):
    env()
    if stage in ('test','select40'):
        import torch
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.manual_seed(SEED)
    if stage=='pins':
        write(R/'inputs.json',pins())
    elif stage=='test':
        runpy.run_path('tests/040/synthetic.py',run_name='__main__')
    elif stage=='bench':
        import forward
        forward.bench()
        seal_files=['preflight.json']+[f'toy{n}.json' for n in (64,*forward.BUCKETS)]
        write(P/'bench.lock',dict(at=now(),files={n:sha(P/n) for n in seal_files}))
    elif stage=='freeze':
        freeze()
        lock()
    else:
        lock()
        if stage=='formal':
            import forward
            forward.formal()
        elif stage=='release':
            for k in ('build','select40','formal','main','history'):
                verify(k)
                for f in read(P/(k+'.lock'))['files']:
                    if f.endswith('.csv'):
                        with (R/f).open('xb') as out:
                            out.write((P/f).read_bytes())
            import public
            assert public.audit()==int(csvread(P/'decision.csv')[0]['first'])
            write(P/'release.lock',dict(at=now(),files={f.name:sha(f) for f in R.glob('*.csv')}))
        else:
            __import__({'main':'stats'}.get(stage,stage)).run()
        lock()

def used():
    return sum(f.stat().st_size for d in (P,R,Path('src/040'),Path('tests/040')) for f in d.rglob('*') if f.is_file())
def elapsed():
    return time.monotonic()-read(P/'clock.json')['monotonic']
def supervise(stage):
    env()
    previous=[read(P/(s+'.receipt')) for s in STAGES if (P/(s+'.receipt')).exists()]
    require_order(stage,previous)
    start=now()
    t=time.monotonic()
    before=sum(x['wall'] for x in previous)
    assert elapsed()<13200 and before<13200
    if previous:
        assert previous[-1]['output']==sha(Path(previous[-1]['artifact']))
    file=P/(stage+'.log')
    limit=''
    with file.open('xb') as log:
        exe='.private/021/env/Scripts/python.exe' if stage in ('test','bench','select40','formal') else sys.executable
        e=dict(os.environ,CUDA_VISIBLE_DEVICES='0' if stage in ('bench','formal') else '-1')
        proc=subprocess.Popen([exe,'-B','-u',__file__,'worker',stage],env=e,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        peak=cpu=0
        worker_peak=0
        handle=None
        while True:
            rc=proc.poll()
            rss,commit,c=monitor(ctypes.c_void_p(int(proc._handle)))
            pidfile=P/(stage+'.pid')
            if handle is None and pidfile.exists() and pidfile.stat().st_size and rc is None:
                pid=read(pidfile)
                if pid!=proc.pid:
                    kernel=ctypes.windll.kernel32
                    kernel.OpenProcess.restype=ctypes.c_void_p
                    h=kernel.OpenProcess(0x0411,0,pid)
                    if h:
                        handle=ctypes.c_void_p(h)
            if handle:
                w,k,z=monitor(handle)
                worker_peak=max(worker_peak,w,k)
                c+=z
            peak=max(peak,rss,commit)
            cpu=max(cpu,c)
            parent=max(monitor(ctypes.c_void_p(-1))[:2])
            if rc is not None:
                break
            if peak+worker_peak+parent>=12*1024**3 or before+time.monotonic()-t>=13200 or elapsed()>=13200 or used()>=2*1024**3:
                limit='budget'
                if handle:
                    kernel.TerminateProcess(handle,1)
                proc.kill()
            time.sleep(.08)
    if handle:
        kernel.CloseHandle(handle)
    target={'pins':R/'inputs.json','test':file}.get(stage,P/(stage+'.lock'))
    r=dict(stage=stage,start=start,end=now(),exit=rc,limit=limit,wall=time.monotonic()-t,cpu=cpu,peak=peak,
        worker_peak=worker_peak,parent_peak=parent,elapsed=elapsed(),bytes=used(),code=sig(snapshot()),log=sha(file),artifact=target.as_posix(),
        previous=sig(previous[-1]) if previous else '',output=sha(target) if target.exists() else '',
        access=sha(P/(stage+'.access')) if (P/(stage+'.access')).exists() else '')
    write(P/(stage+'.receipt'),r)
    print(stage,rc,round(r['wall'],3),peak,limit,flush=True)
    assert not limit and rc==0 and r['output'] and r['access'] and peak+worker_peak+parent<12*1024**3
    assert r['bytes']<2*1024**3 and before+r['wall']<13200 and r['elapsed']<13200

if __name__=='__main__':
    if sys.argv[1]=='worker':
        faulthandler.enable()
        stage=sys.argv[2]
        write(P/(stage+'.pid'),os.getpid())
        events=access(stage)
        try:
            worker(stage)
        finally:
            events.append(dict(self_peak=monitor(ctypes.c_void_p(-1))))
            write(P/(stage+'.access'),events)
    else:
        for stage in sys.argv[1:]:
            supervise(stage)
