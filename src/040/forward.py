"""Only rendered token IDs reach the model. Offline, single sequence, no gradient."""
from common import *
import math,struct,random,statistics,subprocess

LIMIT=6*1024**3
BUCKETS=(256,768,1536)

def idle():
    flags=dict(creationflags=subprocess.CREATE_NO_WINDOW)
    info=subprocess.check_output(['nvidia-smi','--query-gpu=index,memory.free,utilization.gpu,pstate',
             '--format=csv,noheader,nounits'],**flags).decode().strip().splitlines()
    gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name','--format=csv,noheader'],**flags).decode().strip()
    status=subprocess.check_output(['nvidia-smi'],**flags).decode(errors='replace')
    import re
    assert len(info)==1 and 'RTX 4060 Laptop' in gpu and not re.search(r'\sC\s+',status)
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
        self.ref=self.model.score.weight.detach()[0].cpu().double()
        self.model.score.register_forward_pre_hook(self.capture)
        usage()

    def capture(self,module,args):
        x=args[0]
        assert tuple(x.shape)==(1,self.length,1024) and self.h is None
        self.h=x[0,-1].detach().clone()

    def score(self,ids,phase):
        import torch
        assert phase in self.used and 0<len(ids)<=1536
        assert ids[-1]!=151654 and ids[-2]==151645
        attempted=self.used[phase]
        attempted.append(len(ids))
        assert len(self.used['main'])<=8192 and sum(self.used['main'])<=12582912
        assert sum(self.used['review'])<=49152 and sum(self.used['toy'])<=7744
        assert len(self.used['review'])<=32 and len(self.used['toy'])<=10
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
            self.h=None
            self.length=len(ids)
            val=self.model(input_ids=x,attention_mask=torch.ones_like(x),use_cache=False).logits
            assert tuple(val.shape)==(1,1) and val.dtype==torch.float32
            result=val[0,0].item()
            h=self.h.cpu()
            self.vector=h.numpy().tobytes()
            torch.cuda.synchronize()
            seconds=time.perf_counter()-start
        assert math.isfinite(result) and torch.isfinite(h).all() and len(self.vector)==4096
        dot=torch.dot(h.double(),self.ref).item()
        assert abs(dot-result)<=1e-4*(1+abs(result))
        usage()
        return dict(logit=result.hex(),dot=dot,abs_error=abs(dot-result),vec_sha=hashlib.sha256(self.vector).hexdigest(),tokens=len(ids),seconds=seconds,last=len(ids)-1)

def bench():
    from views import tokenizer,render,independent,wrap
    check_model()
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
        assert len({r['vec_sha'] for r in records})==1
        speed[length]=max(x['seconds'] for x in records)
        write(P/f'toy{length}.json',records)
    record=dict(env=session.env,load=session.info,usage=usage(),max_s=speed,tokenizer=t.__class__.__name__,
                template_hash=sig(t.chat_template),calls=len(session.used['toy']),tokens=sum(session.used['toy']))
    write(P/'preflight.json',record)
    print(record,flush=True)

COUNTS={'main':(8192,32)}

def run_set(session,key):
    verify('select40',['main.ids','main.review','forecast.json'])
    n,r=COUNTS[key]
    tasks=lines(P/(key+'.ids'))
    reviews=read(P/(key+'.review'))
    assert len(tasks)==n and tasks[:r]==reviews
    files=[key+ext for ext in ('.scores','.f32','.reverse','.review_f32')]
    record=[]
    check=[]
    with (P/files[0]).open('x') as out,(P/files[1]).open('xb') as data:
        for i,seq in enumerate(tasks):
            assert elapsed()<13200
            val=session.score(seq,'main')
            data.write(session.vector)
            print(json.dumps(val),file=out,flush=True)
            if i<r:
                check.append(session.vector)
            record.append(val)
            if i%256==0:
                print(key,i+1,n,round(elapsed(),1),usage(),flush=True)
    with (P/files[2]).open('x') as out,(P/files[3]).open('xb') as data:
        for j in range(r-1,-1,-1):
            v=session.score(reviews[j],'review')
            data.write(session.vector)
            print(json.dumps(dict(v,index=j)),file=out,flush=True)
            assert session.vector==check[j]
            assert all(v[k]==record[j][k] for k in ('input_hash','logit','last','vec_sha'))
    write(P/(key+'.usage'),dict(peak=usage(),calls=n,review=r))
    seal('formal',files+[key+'.usage','attempts.jsonl','completed.jsonl','device.jsonl'])
    print('locked',key,n,r,flush=True)


def formal():
    verify('select40',['forecast.json','main.ids','main.review'])
    check_model()
    plan=read(P/'forecast.json')
    assert 14400-elapsed()>=plan['need']
    session=Session('formal')
    pre=read(P/'preflight.json')
    assert session.env==pre['env'] and session.info==pre['load']
    assert session.used['main']==session.used['review']==[] and sum(session.used['toy'])==7744
    run_set(session,'main')
    assert list(map(len,session.used.values()))==[10,8192,32]
