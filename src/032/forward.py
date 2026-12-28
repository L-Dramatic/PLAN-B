"""Only rendered token IDs reach the model. Offline, single sequence, no gradient."""
from common import *
import math,struct,random,statistics,subprocess

LIMIT=6*1024**3
BUCKETS=(256,768,1536)

def idle():
    flags=dict(creationflags=subprocess.CREATE_NO_WINDOW)
    info=subprocess.check_output(['nvidia-smi','--query-gpu=index,memory.free,utilization.gpu,pstate',
             '--format=csv,noheader,nounits'],**flags).decode().strip().splitlines()
    assert len(info)==1
    idx,free,util,state=map(str.strip,info[0].split(','))
    return dict(index=int(idx),free_MiB=int(free),util=int(util),state=state)

def setup():
    import torch,transformers,safetensors,tokenizers
    assert os.environ['CUBLAS_WORKSPACE_CONFIG']==':4096:8'
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    torch.backends.cudnn.benchmark=False
    torch.backends.cudnn.deterministic=True
    torch.use_deterministic_algorithms(True)
    random.seed(SEED)
    torch.manual_seed(SEED)
    assert torch.cuda.is_available() and torch.cuda.device_count()==1
    total=torch.cuda.get_device_properties(0).total_memory
    torch.cuda.set_per_process_memory_fraction(min(1.,LIMIT/total),device=0)
    assert not torch.is_autocast_enabled() and torch.get_default_dtype()==torch.float32
    return dict(torch=str(torch.__version__),transformers=transformers.__version__,safetensors=safetensors.__version__,
                tokenizers=tokenizers.__version__,python=sys.version.split()[0],cuda=torch.version.cuda,
                device=torch.cuda.get_device_name(),threads=torch.get_num_threads(),interop=torch.get_num_interop_threads(),
                deterministic=torch.are_deterministic_algorithms_enabled(),tf32=False,attention='eager',dtype='FP32')

def weights():
    # Bounded safetensors reads on Windows to avoid mapping a full checkpoint.
    # No LM head, no embedding alias or task-head substitution.
    import torch
    from safetensors.torch import load
    from transformers import AutoConfig,Qwen3ForSequenceClassification
    from transformers.models.qwen3.modeling_qwen3 import Qwen3RotaryEmbedding
    cfg=AutoConfig.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    assert (cfg.model_type,cfg.architectures,cfg.num_labels,cfg.num_hidden_layers,cfg.vocab_size,
            cfg.eos_token_id,cfg.pad_token_id)==('qwen3',['Qwen3ForSequenceClassification'],1,28,151936,151645,151654)
    cfg.dtype=torch.float32
    cfg.use_cache=False
    cfg._attn_implementation='eager'
    with torch.device('meta'):
        model=Qwen3ForSequenceClassification(cfg)
    model.model.rotary_emb=Qwen3RotaryEmbedding(cfg).to('cuda')
    params=model.state_dict()
    f=MODEL/'model.safetensors'
    assert digest(f)=='3d69b6b2547da609fabfe9fe21bf7f860bf7ceb5e0bb0a06fcf45005b7076988'
    dtypes={'BF16':(torch.bfloat16,2),'F32':(torch.float32,4),'F16':(torch.float16,2)}
    with f.open('rb') as src:
        n=struct.unpack('<Q',src.read(8))[0]
        assert n<2**22
        desc=json.loads(src.read(n))
        desc.pop('__metadata__',None)
        assert set(desc)==set(params) and desc['score.weight']['shape']==[1,1024]
        for k,meta in sorted(desc.items(),key=lambda kv:kv[1]['data_offsets'][0]):
            lo,hi=meta['data_offsets']
            dims=meta['shape']
            dtype,width=dtypes[meta['dtype']]
            assert list(params[k].shape)==dims and src.tell()==8+n+lo and hi-lo==width*math.prod(dims)
            out=torch.empty(dims,device='cuda',dtype=torch.float32)
            for part in out.flatten().split(2**21):
                size=part.numel()*width
                header=json.dumps({'block':dict(shape=[part.numel()],dtype=meta['dtype'],data_offsets=[0,size])}).encode()
                header+=b' '*(-len(header)%8)
                block=load(struct.pack('<Q',len(header))+header+src.read(size))['block']
                assert block.dtype==dtype
                part.copy_(block.float())
                assert torch.equal(part.cpu(),block.float()) and torch.isfinite(block).all()
            params[k]=out
        assert not src.read(1)
    result=model.load_state_dict(params,strict=True,assign=True)
    assert not result.missing_keys and not result.unexpected_keys
    model.requires_grad_(False)
    model.eval()
    assert len(desc)==311 and sum(v.numel() for v in model.parameters())==596050944
    assert all(t.is_cuda and t.dtype==torch.float32 and not t.requires_grad for t in model.parameters())
    assert all(buf.is_cuda for buf in model.buffers())
    assert model.config._attn_implementation=='eager'
    return model,dict(keys=len(desc),params=sum(v.numel() for v in model.parameters()),
          dtypes=sorted(set(d['dtype'] for d in desc.values())),head=desc['score.weight']['shape'],
          missing=0,extra=0,verified_all_blocks=True,pad=cfg.pad_token_id,eos=cfg.eos_token_id)

def usage():
    import torch
    guard()
    peak=torch.cuda.max_memory_reserved()
    assert peak<=LIMIT
    return dict(allocated=torch.cuda.max_memory_allocated(),reserved=peak)

def calls():
    f=P/'attempts.jsonl'
    rows=[json.loads(s) for s in f.read_bytes().splitlines()] if f.exists() else []
    return {k:[v['tokens'] for v in rows if v['phase']==k] for k in ('toy','main','review')}

class Session:
    def __init__(self,stage):
        self.used=calls()
        state=idle()
        log(P/'device.jsonl',phase=stage,**state)
        assert state['free_MiB']>=5200
        self.env=setup()
        self.model,self.info=weights()
        usage()

    def score(self,ids,phase):
        import torch
        assert phase in self.used and 0<len(ids)<=1536
        assert ids[-1]!=151654 and ids[-2]==151645
        attempted=self.used[phase]
        attempted.append(len(ids))
        assert len(self.used['main'])<=16384 and sum(self.used['main'])<=25165824
        assert sum(self.used['review'])<=98304 and sum(self.used['toy'])<=32768
        assert sum(self.used['review'])+sum(self.used['toy'])<=131072
        guard()
        log(P/'attempts.jsonl',phase=phase,number=len(attempted),tokens=len(ids),input_hash=sig(ids))
        start=time.perf_counter()
        try:
            val=self.execute(ids)
        except BaseException as exc:
            log(P/'completed.jsonl',phase=phase,number=len(attempted),status=type(exc).__name__,seconds=time.perf_counter()-start)
            raise
        log(P/'completed.jsonl',phase=phase,number=len(attempted),status='ok',seconds=val['seconds'])
        return dict(val,input_hash=sig(ids),status='ok')

    def execute(self,ids):
        import torch
        with torch.inference_mode():
            torch.cuda.synchronize()
            start=time.perf_counter()
            x=torch.tensor([ids],dtype=torch.long,device='cuda')
            val=self.model(input_ids=x,attention_mask=torch.ones_like(x),use_cache=False).logits
            assert tuple(val.shape)==(1,1) and val.dtype==torch.float32
            result=val[0,0].item()
            torch.cuda.synchronize()
            seconds=time.perf_counter()-start
        assert math.isfinite(result)
        usage()
        return dict(logit=result.hex(),tokens=len(ids),seconds=seconds,last=len(ids)-1)

def bench():
    from views import tokenizer,render,independent,wrap
    inputs()
    t=tokenizer()
    for prompt in ['Toy','虚构请求']:
        assert render(t,wrap('Test',prompt),' z')==independent(t,'Test',prompt,' z')
    session=Session('preflight')
    speed={}
    for length in (64,*BUCKETS):
        overhead=len(render(t,wrap('Short','Toy'),' z'*8))-8
        ids=render(t,wrap('Short','Toy'),' z'*(length-overhead))
        assert len(ids)==length
        records=[session.score(ids,'toy') for _ in range(1 if length==64 else 3)]
        assert len(set(x['logit'] for x in records))==1
        speed[length]=max(x['seconds'] for x in records)
        write(P/f'toy{length}.json',records)
    record=dict(env=session.env,load=session.info,usage=usage(),max_s=speed,tokenizer=t.__class__.__name__,
                template_hash=sig(t.chat_template),calls=len(session.used['toy']),tokens=sum(session.used['toy']))
    write(P/'preflight.json',record)
    print(record,flush=True)

def estimate(seqs,speed):
    return sum(speed[str(next(t for t in BUCKETS if len(seq)<=t))] for seq in seqs)

def stream():
    with (P/'anonymous.jsonl').open('rb') as src:
        for line in src:
            ids=json.loads(line)
            assert type(ids)==list and all(type(i)==int for i in ids)
            yield ids

def formal():
    lock()
    verify('anonymous')
    bench=read(P/'preflight.json')
    checks=read(P/'review.json')
    lengths=[len(ids) for ids in stream()]
    assert len(lengths)==16384 and sorted(map(int,checks))==list(range(64))
    assert sum(lengths)<=25165824 and sum(map(len,checks.values()))<=98304
    speeds=bench['max_s']
    counts={k:sum(next(x for x in BUCKETS if x>=n)==k for n in lengths+list(map(len,checks.values()))) for k in BUCKETS}
    predicted=sum(speeds[str(k)]*v for k,v in counts.items())
    required=predicted*1.25+120+900+1200
    remaining=14400-elapsed()
    write(P/'forecast.json',dict(predicted=predicted,counts=counts,required=required,remaining=remaining))
    print('forecast',predicted,'required',required,'available',remaining,flush=True)
    assert remaining>=required
    session=Session('formal')
    assert session.env==bench['env'] and session.info==bench['load']
    assert not session.used['main'] and not session.used['review']
    assert 14400-elapsed()>=predicted*1.25+900+1200
    results=[]
    with (P/'scores.jsonl').open('x') as dst:
        for idx,seq in enumerate(stream()):
            assert elapsed()<12300
            val=session.score(seq,'main')
            results.append(val)
            print(json.dumps(val),file=dst,flush=True)
            if idx%256==0:
                print('scored',idx+1,'of',len(lengths),'elapsed',round(elapsed(),2),usage(),flush=True)
    assert len(results)==16384
    audits=[]
    for k in reversed(range(64)):
        ids=checks[str(k)]
        prev=results[k]
        assert prev['input_hash']==sig(ids)
        val=session.score(ids,'review')
        assert val['last']==prev['last']
        diff=abs(float.fromhex(val['logit'])-float.fromhex(prev['logit']))
        log(P/'recheck.jsonl',idx=k,error=diff,**val)
        audits.append(diff)
    write(P/'usage.json',dict(peak=usage(),max_abs=max(audits),nonidentical=sum(x!=0 for x in audits)))
    assert max(audits)==0,'review required'
    seal('forward',['scores.jsonl','recheck.jsonl','usage.json','attempts.jsonl','completed.jsonl'])
    print('inference locked',len(results),len(audits),usage(),flush=True)

if __name__=='__main__':
    meter(sys.argv[1],{'bench':bench,'formal':formal}[sys.argv[1]])
