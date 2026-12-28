"""Read exactly the pinned training object. No dataset client, credentials or URL logs."""
from pathlib import Path
import hashlib,json,time,urllib.request as request,urllib.error as error,urllib.parse as url

P=Path('.private/032')
REV='ae256f4aecbce50694d13ec6b5a1726fe3c4972b'
TRAIN='train-00000-of-00001.parquet'
DATA=P/TRAIN
SOURCE='https://huggingface.co/datasets/microsoft/rpr/resolve/'+REV+'/data/'+TRAIN
SHA='a7f66dc407da77e9c4b54b07b807761f6e7ac8906810c30352074c390f8377c1'
BYTES=13220800
CAP=40*1024**2

def digest(f):
    with f.open('rb') as src:
        return hashlib.file_digest(src,'sha256').hexdigest()

class Manual(request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def get(out,rec,remaining):
    link=SOURCE
    cli=request.build_opener(Manual())
    for _ in range(6):
        loc=url.urlsplit(link)
        assert loc.scheme=='https' and not loc.username and not loc.password and loc.port in (443,None)
        assert loc.hostname=='huggingface.co' or loc.hostname.endswith(('.hf.co','.huggingface.co'))
        try:
            resp=cli.open(request.Request(link,headers={'Accept-Encoding':'identity'}),timeout=90)
        except error.HTTPError as ex:
            resp=ex
        with resp:
            rec['http'].append(resp.code)
            size=resp.headers.get('Content-Length')
            assert not size or int(size)<=remaining
            got=0
            while remaining>0:
                block=resp.read1(min(remaining,2**20))
                if not block:
                    break
                got+=len(block)
                rec['bytes']+=len(block)
                remaining-=len(block)
                if resp.code==200:
                    out.write(block)
            assert remaining>0 and (not size or got==int(size))
            if resp.code in (301,302,303,307,308):
                link=url.urljoin(link,resp.headers['Location'])
                continue
            return resp.code==200
    return False

def acquire():
    for i in (1,2):
        record=P/f'transfer{i}.json'
        if record.exists():
            continue
        used=sum(json.loads(f.read_bytes())['bytes'] for f in P.glob('transfer*.json'))
        if CAP-used<BYTES:
            break
        assert time.monotonic()-json.loads((P/'clock.json').read_bytes())['monotonic']<13200
        tmp=P/f'train{i}.part'
        rec=dict(attempt=i,http=[],bytes=0,verified=False)
        try:
            with tmp.open('xb') as dst:
                ok=get(dst,rec,CAP-used)
            rec.update(size=tmp.stat().st_size,sha256=digest(tmp))
            if ok and rec['size']==BYTES and rec['sha256']==SHA:
                tmp.rename(DATA)
                rec['verified']=True
        except Exception as ex:
            rec['error']=type(ex).__name__
            if isinstance(ex,error.URLError):
                rec['reason']=type(ex.reason).__name__
        with record.open('x') as f:
            json.dump(rec,f)
        print(rec,flush=True)
        if rec['verified']:
            return
    raise RuntimeError('Pinned training object unavailable')

if __name__=='__main__':
    if not DATA.exists():
        acquire()
    assert DATA.stat().st_size==BYTES and digest(DATA)==SHA
