"""Bounded anonymous HTTPS requests. No decoding or signed URL logging."""
import hashlib, json, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

P=Path('.private/028')
R=Path('reports/028')
REV='eb671551fe76ba6d1323fc169d4bb93b73688e65'
PREFIX='https://huggingface.co/datasets/allenai/reward-bench-2-results/resolve/'
FILES={
    'L':('Skywork/Skywork-Reward-V2-Llama-3.1-8B.json','c93e6d7d064c47d2236f474d2f7733dac2716485d64c19f193b2d2b0fdd5e14a'),
    'Q':('Skywork/Skywork-Reward-V2-Qwen3-8B.json','0f8921f28f04e4449ec85f1e528dd9b326b211f8a87e3894833d8ba24d6ec574'),
    'W':('Qwen/WorldPM-72B.json','38e513df9eacd89074653cba25e792ab2dcd38dd5251ee2f0ce80873f2d3dd48')}
CAP=128*1024**2

def sha(b):
    return hashlib.sha256(b).hexdigest()

class Manual(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def download(url,attempt,remain,out):
    client=urllib.request.build_opener(Manual())
    for hop in range(7):
        parts=urllib.parse.urlsplit(url)
        assert parts.scheme=='https' and parts.port in (None,443) and not parts.username and not parts.password
        host=parts.hostname
        assert host in ('huggingface.co','hf.co') or host.endswith(('.huggingface.co','.hf.co'))
        assert remain>0 and time.monotonic()-1353279.5394733<9500
        req=urllib.request.Request(url,headers={'Accept-Encoding':'identity','User-Agent':'Python-urllib/3.14'})
        try:
            resp=client.open(req,timeout=90)
        except urllib.error.HTTPError as e:
            resp=e
        with resp:
            code=resp.code
            attempt['http'].append(code)
            while remain:
                b=resp.read1(min(65536,remain))
                if not b:
                    break
                attempt['bytes']+=len(b)
                remain-=len(b)
                if code==200:
                    out.write(b)
            assert remain>0
            if code in (301,302,303,307,308):
                url=urllib.parse.urljoin(url,resp.headers['Location'])
                continue
            return code==200
    return False

def acquire():
    assert __debug__ and P.resolve()==Path.cwd()/P
    ledger=P/'requests.jsonl'
    assert not ledger.exists()
    total=0
    meta={}
    for key,(path,digest) in FILES.items():
        f=P/(key+'.json')
        entry=meta[key]=dict(path='eval-set-scores/'+path,sha256=digest,cache=f.exists(),attempts=[])
        if not f.exists():
            for i,rev in enumerate((REV,'main'),1):
                a=dict(revision=rev,http=[],bytes=0)
                entry['attempts'].append(a)
                tmp=P/f'{key}-{i}.part'
                with ledger.open('a') as log:
                    print(json.dumps(dict(file=key,attempt=i)),file=log)
                try:
                    with tmp.open('xb') as out:
                        good=download(PREFIX+rev+'/'+entry['path'],a,CAP-total,out)
                    if good:
                        a['actual']=sha(tmp.read_bytes())
                        if a['actual']==digest:
                            tmp.rename(f)
                except Exception as err:
                    a['error']=type(err).__name__
                    if isinstance(err,urllib.error.URLError):
                        a['reason']=type(err.reason).__name__
                total+=a['bytes']
                with ledger.open('a') as log:
                    print(json.dumps(dict(file=key,**a)),file=log)
                print(key,a,flush=True)
                if f.exists() or total>=CAP:
                    break
        entry['verified']=f.is_file() and sha(f.read_bytes())==digest
        entry['size']=f.stat().st_size if f.is_file() else None
    data=dict(prefix=PREFIX,revision=REV,files=meta,body_bytes=total,cap=CAP)
    with (R/'inputs.json').open('xb') as out:
        out.write((json.dumps(data,indent=2)+'\n').encode())
    print('verified',sum(e['verified'] for e in meta.values()),'bytes',total)

if __name__=='__main__':
    acquire()
