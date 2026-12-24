"""Only parent metadata and four raw blobs at one revision. No redirects."""
import subprocess,urllib.request as url,urllib.error,time
from store import *

class Fixed(url.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def request(link):
    opener = url.build_opener(Fixed)
    for trial in range(3):
        received = 0
        budget = 12*1024**2-sum(r['bytes'] for r in log)-65536
        assert budget>0
        entry = dict(url=link,at=now(),trial=trial)
        try:
            with opener.open(url.Request(link,headers={'Accept-Encoding':'identity',
                             'User-Agent':'PLAN-B-research'}),timeout=40) as res:
                assert res.geturl()==link and res.status==200
                n = int(res.headers.get('Content-Length',0))
                assert n<=budget
                buf = bytearray()
                while received<budget:
                    chunk = res.read(min(16384,budget-received))
                    if not chunk:
                        break
                    received += len(chunk)
                    buf.extend(chunk)
                assert received<budget and (not n or n==received)
                entry['status'] = 200
                return bytes(buf)
        except (OSError,urllib.error.URLError) as e:
            entry['status'] = getattr(e,'code',type(e).__name__)
            if isinstance(e,urllib.error.HTTPError):
                received += len(e.read(min(16384,budget-received)))
            if trial==2 or entry['status'] in (403,404):
                raise
            time.sleep(2)
        finally:
            entry.update(bytes=received,end=now())
            log.append(entry)
            save(P/f'http-{len(log)}.json',entry)


def get(c,rel):
    parent = f'https://api.github.com/repos/{REPO}/contents/{rel.rsplit("/",1)[0]}?ref={REV}'
    loc = f'https://raw.githubusercontent.com/{REPO}/{REV}/{rel}'
    meta = P/(c+'.meta.json')
    raw = P/(c+'.raw')
    if not meta.exists():
        match, = [x for x in json.loads(request(parent)) if x['path']==rel and x['type']=='file']
        save(meta,{k:match[k] for k in ('path','size','sha','type','download_url')})
    m = read(meta)
    assert m['download_url']==loc and m['path']==rel
    if not raw.exists():
        with_bytes = request(loc)
        with raw.open('xb') as f:
            f.write(with_bytes)
    blob = subprocess.check_output(['git','hash-object','--no-filters',str(raw)]).decode().strip()
    assert blob==m['sha'] and raw.stat().st_size==m['size']
    with raw.open('rb') as file:
        assert file.read(128).lstrip().startswith(b'[')
    return dict(url=loc,contents=parent,verified=now(),size=m['size'],git_blob=blob,
                contents_blob=m['sha'],sha256=sha(raw))


if __name__=='__main__':
    guard('tests')
    assert not (P/'download.lock.json').exists()
    log = [read(f) for f in sorted(P.glob('http-*.json'),key=lambda x:int(x.stem.split('-')[1]))]
    files = {}
    for c,path in ALLOW.items():
        try:
            files[c] = get(c,path)
            print(c,files[c]['size'],files[c]['git_blob'],flush=True)
        except urllib.error.HTTPError as e:
            if e.code!=404:
                raise
            files[c] = dict(error='HTTP 404')
    save(P/'download.json',dict(files=files,requests=log,bytes=sum(x['bytes'] for x in log)))
    seal('download',[P/'download.json',*P.glob('*.raw'),*P.glob('*.meta.json'),*P.glob('http-*.json')])
