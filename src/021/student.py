"""Blind scorer. No selection keys, rewards, roles or teacher scores are decoded."""
from common import *
from array import array
import platform
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',
    DO_NOT_TRACK='1',CUBLAS_WORKSPACE_CONFIG=':4096:8',TOKENIZERS_PARALLELISM='false')
used={'formal':0,'extra':0}
caps={'formal':1179648,'extra':65536}

def stat_lp(vec):
    assert len(vec)>=2 and all(math.isfinite(v) and v<=1e-5 for v in vec)
    total=math.fsum(vec)
    avg=total/len(vec)
    return total,avg,round(avg*1e6),round(math.fsum(vec[:-1])/(len(vec)-1)*1e6)

def score_slots(p,t):
    return [(p-1+i,p+i) for i in range(t)]

def charge(tag,n):
    kind='formal' if tag=='formal' else 'extra'
    assert elapsed()<13180 and 3<=n<=2048 and used[kind]+n<=caps[kind]
    used[kind]+=n
    log(P/'calls.jsonl',dict(tag=tag,n=n,used=used.copy()))

def observation():
    ram=peak()
    gpu=torch.cuda.max_memory_allocated() if cuda else 0
    reserve=torch.cuda.max_memory_reserved() if cuda else 0
    assert ram<11*2**30 and max(gpu,reserve)<5.5*2**30
    return dict(peak_ram=ram,allocated=gpu,reserved=reserve,cpu=time.process_time())

def finish(v,t):
    assert len(v)==t
    return v,stat_lp(v)

def manual(ids,p,tag):
    t=ids.shape[1]-p
    charge(tag,ids.shape[1])
    h=model.model(input_ids=ids,attention_mask=torch.ones_like(ids),use_cache=False,return_dict=True).last_hidden_state
    head=model.get_output_embeddings()
    assert h.dtype==torch.float32
    pieces=[]
    for a in range(0,t,64):
        b=min(t,a+64)
        logits=head(h[0,p-1+a:p-1+b]).float()
        target=ids[0,p+a:p+b]
        pieces.append(logits.gather(1,target[:,None])[:,0]-logits.logsumexp(-1))
        del logits
    return finish(torch.cat(pieces).cpu().double().tolist(),t)

def cross(ids,p,full):
    charge('labels' if full else 'audit',ids.numel())
    labels=ids.clone()
    labels[:,:p]=-100
    assert labels[0,-1].item()==EOS
    if full:
        output=model(input_ids=ids,attention_mask=torch.ones_like(ids),labels=labels,use_cache=False,return_dict=True)
        loss=output.loss.item()
        all_lp=-torch.nn.functional.cross_entropy(output.logits[0,:-1],labels[0,1:],ignore_index=-100,reduction='none')
        v=all_lp[labels[0,1:]!=-100].cpu().double().tolist()
        assert abs(-loss-math.fsum(v)/len(v))<=.0001
    else:
        state=model.model(input_ids=ids,attention_mask=torch.ones_like(ids),use_cache=False,return_dict=True)[0][0]
        ix=(labels[0]!=-100).nonzero(as_tuple=True)[0]
        v=[]
        for pos in ix.split(31):
            out=model.lm_head(state.index_select(0,pos-1))
            y=labels[0].index_select(0,pos)
            v.extend((-torch.nn.functional.cross_entropy(out,y,reduction='none')).cpu().double().tolist())
            del out
    return finish(v,ids.numel()-p)

def errors(a,b):
    mx=max(abs(x-y) for x,y in zip(a[0],b[0],strict=True))
    return dict(max_abs=mx,mean_abs=abs(a[1][1]-b[1][1]),delta=b[1][2]-a[1][2],deltaN=b[1][3]-a[1][3])

def validate(v):
    assert v['max_abs']<=.0005 and v['mean_abs']<=.0001

def fake(n):
    ids=torch.randint(0,EOS,(1,n),generator=rng)
    ids[0,-1]=EOS
    return ids.to(device)

def tensor(item):
    x,y=item
    p=len(x)//4
    ids=torch.tensor([array('i',x+y).tolist()],dtype=torch.long,device=device)
    assert p>0 and ids.numel()<=2048 and ids[0,-1].item()==EOS
    return ids,p

def run():
    import metrics,rebuild
    control=read(P/'recheck.json')
    data=load('tokens.bin')
    total=sum((len(x)+len(y))//4 for x,y in data)
    assert len(control)==8 and len(data)<=576 and total<=caps['formal']
    vals=[]
    tests=[]
    for n,p in [(17,4),(148,10)]:
        ids=fake(n)
        a=manual(ids,p,'test')
        b=cross(ids,p,True)
        diff=errors(a,b)
        log(P/'validation.jsonl',diff)
        validate(diff)
        tests.append(diff)
        vals.append(a[1][2])
    # All scoring-to-decision plumbing uses synthetic values only here.
    mock=[]
    for c in CELLS:
        row=dict(cell=c,rank=1,qid=c)
        for k,i,j in EDGES:
            d=[vals[0],vals[1],vals[0]][j]-[vals[0],vals[1],vals[0]][i]
            row.update({k+u:v for u,v in dict(d=d,dn=d,S=0,R=1,N=1,ratio='0',gap=1).items()})
        mock.append(row)
    rebuild.decision(mock,metrics.compute(mock))
    manual(fake(256),1,'warm')
    times=[]
    for n in [512,1024,2048]:
        ids=fake(n)
        if cuda:
            torch.cuda.synchronize()
        t=time.perf_counter()
        manual(ids,1,'speed')
        if cuda:
            torch.cuda.synchronize()
        times.append(dict(n=n,sec=time.perf_counter()-t,**observation()))
    unit=max(r['sec']/r['n'] for r in times)
    estimate=1.5*unit*(total+16384)
    left=13200-elapsed()
    save(P/'speed.json',dict(tests=tests,times=times,total=total,estimate=estimate,remaining=left,passed=estimate<=left))
    print('speed',read(P/'speed.json'),flush=True)
    lock('speed',['speed.json','validation.jsonl'],'environment')
    if estimate>left:
        raise TimeoutError('timing gate')
    scores=[]
    for i,item in enumerate(data):
        if i%3==0:
            assert elapsed()+1.5*unit*(16384+total-used['formal'])<=13200
            assert used['formal']+sum((len(x)+len(y))//4 for x,y in data[i:i+3])<=caps['formal']
            observation()
        v=manual(*tensor(item),'formal')
        dump('vectors/'+str(i)+'.bin',v)
        scores.append(v[1])
        if i%30==29 or i==len(data)-1:
            m=dict(completed=i+1,**observation())
            log(P/'progress.jsonl',m)
            print(now(),m,flush=True)
    assert used['formal']==total and len(scores)==len(data)
    dump('student.bin',scores)
    lock('student',['student.bin','progress.jsonl']+['vectors/'+str(i)+'.bin' for i in range(len(data))],'speed')
    checks=[]
    for i in reversed(control):
        ref=cross(*tensor(data[i]),False)
        dump('audit'+str(i)+'.bin',ref)
        diff=errors(load('vectors/'+str(i)+'.bin'),ref)
        checks.append(dict(idx=i,**diff))
    save(P/'audit.json',dict(checks=checks,used=used,**observation()))
    for r in checks:
        validate(r)
    lock('audit',['audit.json','calls.jsonl']+['audit'+str(i)+'.bin' for i in control],'student')

if __name__=='__main__':
    guard('acquire')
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
    model,info=Qwen3ForCausalLM.from_pretrained(str(P/'model'),local_files_only=True,trust_remote_code=False,
           use_safetensors=True,dtype=torch.float32,attn_implementation='eager',output_loading_info=True)
    assert not any(info.values()) and model.config.vocab_size==151936
    model.eval().requires_grad_(False).to(device)
    model.config.use_cache=False
    assert all(v.dtype==torch.float32 for v in model.parameters())
    assert model.lm_head.weight.data_ptr()==model.model.embed_tokens.weight.data_ptr()
    save(P/'environment.json',dict(platform=platform.system(),python=platform.python_version(),torch=torch.__version__,
        transformers=transformers.__version__,safetensors=safetensors.__version__,device=device,cuda=torch.version.cuda,
        threads=torch.get_num_threads(),interop=torch.get_num_interop_threads(),seed=SEED,tf32=False,amp=False,
        deterministic=True,attention='eager',weights=info,dtype='float32',**observation()))
    lock('environment',['environment.json'],'acquire')
    with torch.inference_mode():
        run()
