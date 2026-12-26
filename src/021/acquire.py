"""Installed CUDA torch is reused via a system-site-packages venv.
Only missing binary dependencies come from PyPI. No pip index, Hub client or remote code."""
from transport import *
import subprocess,io
from pip._vendor.packaging.tags import sys_tags
from pip._vendor.packaging.utils import parse_wheel_filename

packages="""transformers==4.57.3 huggingface-hub==0.36.0 tokenizers==0.22.1
safetensors==0.7.0 packaging==25.0 pyyaml==6.0.3 regex==2025.11.3
requests==2.32.5 tqdm==4.67.1 colorama==0.4.6 certifi==2025.11.12
charset-normalizer==3.4.4 idna==3.11 urllib3==2.6.3 psutil==7.2.2""".split()

def wheels():
    w=P/'wheels'
    w.mkdir(exist_ok=True)
    supported=list(sys_tags())
    picks=[]
    for item in packages:
        name,version=item.split('==')
        meta=w/(name+'.json')
        if not meta.exists():
            f=io.BytesIO()
            get(f'https://pypi.org/pypi/{name}/{version}/json',name,f,2**20)
            put(meta,f.getvalue())
        urls=read(meta)['urls']
        pool=[]
        for rec in urls:
            if rec['yanked'] or rec['packagetype']!='bdist_wheel':
                continue
            fn=rec['filename']
            tags=parse_wheel_filename(fn)[3]
            if tags.intersection(supported):
                pool.append((min(supported.index(t) for t in tags if t in supported),fn,rec))
        _,fn,rec=min(pool)
        assert Path(fn).name==fn
        picks.append((w/fn,rec))
    total=sum(r['size'] for p,r in picks if not p.exists())
    assert total+traffic('wheel')<=768*2**20
    print('wheel preflight bytes',total,flush=True)
    for p,r in picks:
        if not p.exists():
            f=io.BytesIO()
            assert get(r['url'],p.name,f,r['size'])==r['size']
            assert hashlib.sha256(f.getvalue()).hexdigest()==r['digests']['sha256']
            put(p,f.getvalue())
        assert sha(p)==r['digests']['sha256']
    v=P/'env'
    exe=v/'Scripts/python.exe'
    if not exe.exists():
        subprocess.run([sys.executable,'-m','venv','--without-pip','--system-site-packages',str(v)],check=True)
    subprocess.run([sys.executable,'-m','pip','--isolated','--disable-pip-version-check','--python',str(exe),
                    'install','--no-index','--no-deps','--no-compile',*[str(p) for p,r in picks]],check=True)
    subprocess.run([str(exe),'-B','-c','import torch,transformers,psutil,safetensors; from transformers import Qwen3ForCausalLM;print(torch.__version__,transformers.__version__,torch.cuda.is_available())'],check=True)
    return {p.name:dict(size=r['size'],sha256=sha(p)) for p,r in picks}

def fetch():
    cache=Path(os.getenv('HF_HUB_CACHE',Path(os.getenv('HF_HOME',Path.home()/'.cache/huggingface'))/'hub'))
    local=cache/('models--'+MODEL.replace('/','--'))/'snapshots'/MREV
    dest=P/'model'
    dest.mkdir(exist_ok=True)
    result={}
    for name,maxsize in [('config.json',2**18),('model.safetensors',1300000000)]:
        p=dest/name
        mode='reused'
        if not p.exists():
            if (local/name).is_file():
                assert (local/name).stat().st_size<=maxsize
                import shutil
                shutil.copyfile(local/name,p)
            else:
                mode='official'
                temp=dest/(name+'.part')
                with temp.open('xb') as f:
                    get(f'https://huggingface.co/{MODEL}/resolve/{MREV}/{name}',name,f,maxsize)
                temp.rename(p)
        h=sha(p)
        if name=='config.json':
            cfg=read(p)
            assert [cfg[k] for k in ['architectures','vocab_size','num_hidden_layers','hidden_size','tie_word_embeddings','eos_token_id','model_type']]==[['Qwen3ForCausalLM'],151936,28,1024,True,151643,'qwen3']
        else:
            assert h==WEIGHT
        result[name]=dict(size=p.stat().st_size,sha256=h,mode=mode)
    return result

if __name__=='__main__':
    guard('teacher')
    assert read(P/'material.json')['K']>=32 and sys.version_info[:2]==(3,13)
    wheels_info=wheels()
    model=fetch()
    save(P/'acquisition.json',dict(wheels=wheels_info,model=model,model_bytes=traffic('model'),dependency_bytes=traffic('wheel')))
    lock('acquire',['acquisition.json','model/config.json','model/model.safetensors'],'teacher')
