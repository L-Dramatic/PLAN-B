"""Local low-memory loader. Consume the pinned safetensors in contiguous
BF16 row blocks via safetensors.torch, cast losslessly to FP32 on device.
No retokenization, generation, or scoring here."""
from common import *
import struct

def stream_weights(device):
    import torch
    from safetensors.torch import load as load_block
    from transformers import AutoConfig,Qwen3ForCausalLM
    from transformers.models.qwen3.modeling_qwen3 import Qwen3RotaryEmbedding
    cfg=AutoConfig.from_pretrained(P/'model',local_files_only=True,trust_remote_code=False)
    cfg.dtype=torch.float32
    cfg._attn_implementation='eager'
    with torch.device('meta'):
        net=Qwen3ForCausalLM(cfg)
    net.model.rotary_emb=Qwen3RotaryEmbedding(cfg)
    target=net.state_dict()
    path=P/'model/model.safetensors'
    assert sha(path)==WEIGHT
    with path.open('rb') as f:
        n=struct.unpack('<Q',f.read(8))[0]
        head=json.loads(f.read(n))
        assert head.pop('__metadata__')['format']=='pt'
        assert set(head)==set(target)-{'lm_head.weight'} and cfg.tie_word_embeddings
        for name,v in sorted(head.items(),key=lambda kv:kv[1]['data_offsets'][0]):
            start,end=v['data_offsets']
            shape=v['shape']
            assert v['dtype']=='BF16' and list(target[name].shape)==shape
            assert f.tell()==8+n+start and end-start==2*math.prod(shape)
            param=torch.empty(shape,device=device,dtype=torch.float32)
            for dst in param.reshape(-1).split(2**21):
                size=2*dst.numel()
                h=json.dumps({'v':dict(dtype='BF16',shape=[dst.numel()],data_offsets=[0,size])}).encode()
                h+=b' '*((-len(h))%8)
                src=load_block(struct.pack('<Q',len(h))+h+f.read(size))['v']
                assert src.dtype==torch.bfloat16
                dst.copy_(src.float())
                assert torch.equal(dst.cpu(),src.float())
                del src
            target[name]=param
        assert not f.read(1)
    target['lm_head.weight']=target['model.embed_tokens.weight']
    info=net.load_state_dict(target,strict=True,assign=True)
    net.tie_weights()
    assert not info.missing_keys and not info.unexpected_keys
    return net,dict(missing_keys=[],unexpected_keys=[],mismatched_keys=[],error_msgs=[])
