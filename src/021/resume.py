"""Recovery only from the Windows mmap failure before any forward."""
from common import *
import platform,student
from stream_weights import stream_weights

def repair():
    guard('acquire')
    assert not (P/'calls.jsonl').exists()
    sys.path.insert(0,'tests/021')
    from synthetic import tests
    evidence=dict(at=now(),previous=sha(Path('src/021/student.py')),error='OSError 1455 at safe_open, no model forward, about 2 GiB system commit headroom',
        fix='Stream same authenticated safetensors, FP32 exact per-block copy check, strict state keys and tied weights. Original student.run unchanged. No formal or extra tokens consumed before recovery.',
        regression=tests(),files={})
    paths=[]
    for name in ['resume.py','stream_weights.py']:
        src=Path('src/021')/name
        compile(src.read_bytes(),name,'exec')
        put(P/'snapshot'/name,src.read_bytes())
        paths.append('snapshot/'+name)
        evidence['files'][src.as_posix()]=sha(src)
    save(P/'repair.json',evidence)
    lock('repair',paths+['repair.json'],'acquire')

def revision():
    guard('repair')
    assert not (P/'calls.jsonl').exists()
    sys.path.insert(0,'tests/021')
    from synthetic import tests
    src=Path('src/021/resume.py')
    evidence=dict(at=now(),previous=sha(P/'snapshot/resume.py'),error='NameError at environment recording before any forward',
        fix='Bind observation via student after assigning module globals',regression=tests(),
        files={src.as_posix():sha(src),'src/021/stream_weights.py':sha(P/'snapshot/stream_weights.py')})
    put(P/'snapshot/resume2.py',src.read_bytes())
    save(P/'revision.json',evidence)
    lock('revision',['revision.json','snapshot/resume2.py'],'repair')

def score():
    guard('revision')
    import torch,transformers,safetensors
    from transformers import Qwen3ForCausalLM
    cuda=os.environ['PLAN_DEVICE']=='cuda'
    device='cuda:0' if cuda else 'cpu'
    assert not (P/'calls.jsonl').exists()
    (P/'vectors').mkdir(exist_ok=True)
    torch.set_num_threads(1 if cuda else 4)
    torch.set_num_interop_threads(1)
    torch.manual_seed(SEED)
    rng=torch.Generator().manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    torch.backends.cudnn.benchmark=False
    if cuda:
        assert torch.cuda.device_count()==1 and torch.cuda.mem_get_info()[0]>=4*2**30
        torch.cuda.set_per_process_memory_fraction(5*2**30/torch.cuda.mem_get_info()[1])
    model,info=stream_weights(device)
    assert not any(info.values()) and model.config.vocab_size==151936
    model.eval().requires_grad_(False).to(device)
    model.config.use_cache=False
    assert all(v.dtype==torch.float32 for v in model.parameters())
    assert model.lm_head.weight.data_ptr()==model.model.embed_tokens.weight.data_ptr()
    student.torch,student.model,student.cuda,student.rng,student.device=torch,model,cuda,rng,device
    save(P/'environment.json',dict(platform=platform.system(),python=platform.python_version(),torch=torch.__version__,
        transformers=transformers.__version__,safetensors=safetensors.__version__,device=device,cuda=torch.version.cuda,
        threads=torch.get_num_threads(),interop=torch.get_num_interop_threads(),seed=SEED,tf32=False,amp=False,
        deterministic=True,attention='eager',weights=info,dtype='float32',**student.observation()))
    lock('environment',['environment.json'],'revision')
    with torch.inference_mode():
        assert model.config._attn_implementation=='eager'
        student.run()


if __name__=='__main__':
    if sys.argv[1]=='repair':
        repair()
    elif sys.argv[1]=='revision':
        revision()
    else:
        assert sys.argv[1]=='student'
        for name,h in read(P/'revision.json')['files'].items():
            assert sha(Path(name))==h
        rec=dict(stage='student_stream',begin=now(),status='ok')
        t=time.perf_counter()
        try:
            score()
        except BaseException as exc:
            rec['status']=type(exc).__name__
            raise
        finally:
            log(P/'meter.jsonl',dict(**rec,seconds=time.perf_counter()-t,cpu=time.process_time(),peak=peak(),disk=disk()))
