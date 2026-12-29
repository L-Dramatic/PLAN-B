"""External CPU-only supervisor. Each worker is launched once and owns its log."""
from common import *
import subprocess,faulthandler,random

def worker(stage):
    faulthandler.enable()
    init()
    if stage in ('numeric','synthetic'):
        import runpy
        runpy.run_path('tests/038/'+stage+'.py',run_name='__main__')
    elif stage=='preflight':
        v=inputs()
        assert len(v['files'])==11
        write(OUT/'inputs.json',v)
        print('byte audit passed',len(v['files']))
    elif stage=='freeze':
        from freeze import freeze
        freeze()
    else:
        lock()
        if stage=='build':
            from prepare import build
            build()
        elif stage.startswith('fit_'):
            from solver import train
            f,k=stage[4:].split('_')
            train(int(f),k)
        elif stage=='audit':
            from solver import audit
            audit()
        elif stage=='route':
            from prepare import route
            route()
        elif stage=='predict':
            from predict import run
            run()
        elif stage=='score':
            from evaluate import run
            run()
        else:
            raise ValueError(stage)
    print('ok',stage,guard())

def sample(proc):
    class Mem(ctypes.Structure):
        _fields_=[('size',ctypes.c_uint32),('faults',ctypes.c_uint32)]+[(f'm{i}',ctypes.c_size_t) for i in range(8)]
    q=Mem()
    q.size=ctypes.sizeof(q)
    handle=ctypes.c_void_p(int(proc._handle))
    assert ctypes.windll.psapi.GetProcessMemoryInfo(handle,ctypes.byref(q),q.size)
    times=[ctypes.c_uint64() for _ in range(4)]
    assert ctypes.windll.kernel32.GetProcessTimes(handle,*[ctypes.byref(t) for t in times])
    return q.m0,q.m7,(times[2].value+times[3].value)/1e7

def supervise(stage):
    guard()
    path=P/'process.jsonl'
    prior=lines(path) if path.exists() else []
    assert not any(d['exit']!=0 for d in prior)
    success=[d['stage'] for d in prior if d['stage'].startswith('fit_')]
    order=['preflight','synthetic','numeric','freeze','build']+['fit_'+tag(*job) for job in slots()]+['audit','route','predict','score']
    assert [x['stage'] for x in prior]+[stage]==order[:len(prior)+1]
    script='src/038/control.py'
    argv=[sys.executable,'-B','-u',script,'worker',stage]
    start=now()
    t=time.monotonic()
    latest=success[-1] if success else ''
    wall_cpu=0.
    peak=commit=0
    filename=P/(stage+'.log')
    protocol=digest(OUT/'protocol.json') if (OUT/'protocol.json').exists() else ''
    source=digest(OUT/'inputs.json') if (OUT/'inputs.json').exists() else digest(OUT/'TASK.md')
    if stage.startswith('fit_'):
        f,k=stage[4:].split('_')
        source=sig([digest(P/f'train{f}{a}.lock') for a in ['']])
    else:
        dependency=dict(audit='design',route='fits',predict='feeds',score='blind')
        if stage in dependency:
            source=digest(P/(dependency[stage]+'.lock'))
    with filename.open('xb') as out:
        proc=subprocess.Popen(argv,stdout=out,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        while True:
            done=proc.poll()
            rss,page,c=sample(proc)
            peak=max(peak,rss)
            commit=max(commit,page)
            wall_cpu=max(wall_cpu,c)
            if done is not None:
                break
            if max(peak,commit)+guard()>=8*1024**3:
                proc.kill()
            time.sleep(.04)
    if done==0 and stage.startswith('fit_'):
        latest=stage
    disk=sum(f.stat().st_size for f in P.rglob('*') if f.is_file())
    stats=P/(stage+'.usage')
    usage=read(stats) if stats.exists() else {}
    item=dict(previous=sig(prior[-1]) if prior else '',stage=stage,start=start,end=now(),exit=done,last_fit=latest,wall=time.monotonic()-t,
        cpu=usage.get('cpu'),peak=usage.get('peak'),launcher_peak=peak,launcher_cpu=wall_cpu,
        supervisor_peak=guard(),disk=disk,elapsed=elapsed(),
        protocol=protocol,input_sha=source,script_sha=digest(Path(script)),log_sha=digest(filename))
    if done==0:
        asset={'preflight':OUT/'inputs.json','freeze':P/'lock.json','build':P/'design.lock',
            'audit':P/'scales.lock','route':P/'routing.lock','predict':P/'blind.lock','score':P/'analysis.lock'}
        item['output_sha']=digest(P/(stage[4:]+'.lock') if stage.startswith('fit_') else asset.get(stage,filename))
        item['access_sha']=digest(P/(stage+'.access'))
        item['code_sha']=sig({p.as_posix():digest(p) for d in ['src/038','tests/038'] for p in Path(d).glob('*.py')})
    log(path,**item)
    print(stage,done,latest,round(item['wall'],2),usage,flush=True)
    if done!=0 or not usage or disk>=2*1024**3 or max(peak,commit)+guard()+usage['peak']>=8*1024**3:
        raise SystemExit(1)

if __name__=='__main__':
    if sys.argv[1]=='worker':
        try:
            events=access(sys.argv[2])
            worker(sys.argv[2])
        finally:
            write(P/(sys.argv[2]+'.access'),events)
            write(P/(sys.argv[2]+'.usage'),dict(cpu=time.process_time(),peak=guard()))
    else:
        for stage in sys.argv[1:]:
            supervise(stage)
