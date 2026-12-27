"""Anonymous official files only. Manual redirects, bounded bodies, no URL logging."""
from pathlib import Path
import urllib.request as req,urllib.error as err,urllib.parse as url
import json,time,hashlib,sys

P=Path('.private/030')
MODEL=P/'model'
REV='8c14a4e9e6321deaf572544339b16b8d6bbe8886'
ID='Skywork/Skywork-Reward-V2-Qwen3-0.6B'
DATA='c192fe968c15520352c7e7d9a853a3900f612d06'
BLOB='db482ee5634f5be8cb17ef46fe14c51c523ebea4'
HF='https://huggingface.co/'
PREFIX=HF+ID+'/resolve/'+REV+'/'
HASH={'model.safetensors':'3d69b6b2547da609fabfe9fe21bf7f860bf7ceb5e0bb0a06fcf45005b7076988',
      'tokenizer.json':'aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4'}
CFG=['config.json','tokenizer_config.json','special_tokens_map.json','added_tokens.json','chat_template.jinja','merges.txt','vocab.json']
CAP=2684354560
LOG=P/'transport.jsonl'
BENCH='if_rewardbench.json'
INFO='revision.json'

def digest(f):
    with f.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def blob(f):
    h=hashlib.sha1(('blob '+str(f.stat().st_size)+'\0').encode())
    with f.open('rb') as stream:
        while chunk:=stream.read(1024**2):
            h.update(chunk)
    return h.hexdigest()

def address(name,index):
    if name==BENCH:
        if index==1:
            return 'https://raw.githubusercontent.com/thu-coai/IF-RewardBench/'+DATA+'/data/'+BENCH
        return 'https://api.github.com/repos/thu-coai/IF-RewardBench/contents/data/'+BENCH+'?ref='+DATA
    if name==INFO:
        return HF+'api/models/'+ID+'/revision/'+REV
    assert name in CFG or name in HASH
    return PREFIX+name

def path(name):
    return (P if name in [BENCH,INFO] else MODEL)/name

def history():
    return [json.loads(s) for s in LOG.read_bytes().splitlines()] if LOG.exists() else []

def log(z):
    with LOG.open('a') as f:
        print(json.dumps(z),file=f)

class Manual(req.HTTPRedirectHandler):
    def redirect_request(self,*a):
        return None

def transfer(name,i,f,record,remain):
    link=address(name,i)
    client=req.build_opener(Manual())
    for _ in range(7):
        parts=url.urlsplit(link)
        assert parts.scheme=='https' and not parts.username and not parts.password and parts.port in [None,443]
        host=parts.hostname
        if name==BENCH:
            assert host in ['raw.githubusercontent.com','api.github.com','objects.githubusercontent.com']
        else:
            assert host=='huggingface.co' or host.endswith(('.huggingface.co','.hf.co'))
        assert time.monotonic()-1357902.3965782<12000 and remain>0
        headers={'Accept-Encoding':'identity','User-Agent':'Python-urllib/3'}
        if host=='api.github.com':
            headers['Accept']='application/vnd.github.raw+json'
        try:
            resp=client.open(req.Request(link,headers=headers),timeout=120)
        except err.HTTPError as ex:
            resp=ex
        with resp:
            record['http'].append(resp.code)
            n=resp.headers.get('Content-Length')
            if n and int(n)>remain:
                raise RuntimeError('budget')
            consumed=0
            milestone=128*1024**2
            while remain:
                x=resp.read1(min(1024**2,remain))
                if not x:
                    break
                record['bytes']+=len(x)
                remain-=len(x)
                consumed+=len(x)
                if resp.code==200:
                    f.write(x)
                if consumed>=milestone:
                    print(name,consumed,'bytes',flush=True)
                    milestone+=128*1024**2
                assert time.monotonic()-1357902.3965782<12000
            assert remain>0 and (not n or consumed==int(n))
            if resp.code in (301,302,303,307,308):
                link=url.urljoin(link,resp.headers['Location'])
                continue
            return resp.code==200
    return False

def fetch(name):
    f=path(name)
    if f.exists():
        assert any(a.get('verified') and a['name']==name and a['sha256']==digest(f) for a in history())
        return
    for i in [1,2]:
        prior=history()
        assert sum(a['event']=='begin' for a in prior)==sum(a['event']=='end' for a in prior)
        if any(a['name']==name and a['attempt']==i for a in prior):
            continue
        remain=CAP-sum(a.get('bytes',0) for a in prior)
        if name=='model.safetensors' and remain<1100*1024**2:
            break
        log(dict(event='begin',name=name,attempt=i))
        rec=dict(event='end',name=name,attempt=i,http=[],bytes=0,verified=False)
        temp=P/(name+str(i)+'.part')
        try:
            with temp.open('xb') as dest:
                ok=transfer(name,i,dest,rec,remain)
            if ok:
                rec.update(size=temp.stat().st_size,sha256=digest(temp))
                if name==BENCH:
                    rec['git_blob']=blob(temp)
                    assert rec['git_blob']==BLOB
                elif name==INFO:
                    assert json.loads(temp.read_bytes())['sha']==REV
                elif name in HASH:
                    assert rec['sha256']==HASH[name]
                elif name.endswith('.json'):
                    assert isinstance(json.loads(temp.read_bytes()),dict)
                temp.rename(f)
                rec['verified']=True
        except Exception as ex:
            rec['error']=type(ex).__name__
            if isinstance(ex,err.URLError):
                rec['reason']=type(ex.reason).__name__
        log(rec)
        print(rec,flush=True)
        if rec['verified']:
            return
    raise RuntimeError('file unavailable: '+name)

def obtain():
    assert P.resolve()==Path.cwd()/P
    MODEL.mkdir(exist_ok=True)
    fetch(BENCH)
    fetch(INFO)
    present={f['rfilename'] for f in json.loads(path(INFO).read_bytes())['siblings']}
    assert set(HASH).union(['config.json','tokenizer_config.json'])<=present
    for name in CFG:
        if name in present and name not in ('merges.txt','vocab.json'):
            fetch(name)
    fetch('tokenizer.json')
    if sys.argv[1]=='weights':
        fetch('model.safetensors')
    print('bytes',sum(a.get('bytes',0) for a in history()))

if __name__=='__main__':
    obtain()
