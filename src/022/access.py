"""Only pinned source texts, card and allowlisted T1 files. No cookies or remote execution."""
from common import *
import re,threading,ssl,http.client,subprocess
from urllib import request,parse,error

LIMIT=1536*2**20
mutex=threading.Lock()
def total():
    path=P/'traffic.jsonl'
    return sum(json.loads(r)['received'] for r in path.read_text().splitlines()) if path.exists() else 0
spent=total()
pending=0

def pins():
    task=R/'TASK.md'
    assert sha(task)=='ae9f7744cebadfb27030a638e6f7930f77a8a4d9fbf607ef4e236d1c3c0fd322'
    files=dict(re.findall(r'`([\w./]+)` \| `([a-f0-9]{64})`',task.read_text('utf8')))
    assert len(files)==10
    prior={k:v for k,v in files.items() if '/' not in k}
    for k,h in prior.items():
        p=Path('reports/021')/k
        assert sha(p)==hashlib.sha256(subprocess.check_output(['git','show',BASE+':'+p.as_posix()])).hexdigest()==h
    return prior,{k:v for k,v in files.items() if k not in prior}

class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def stream(url,tag,cap):
    global spent,pending
    opener=request.build_opener(NoRedirect)
    for hop in range(7):
        u=parse.urlsplit(url)
        assert u.scheme=='https' and not u.username and (u.hostname in ['raw.githubusercontent.com','huggingface.co'] or u.hostname.endswith(('.hf.co','.huggingface.co')))
        rec=dict(tag=tag,hop=hop,received=0,status=0,begin=now())
        with mutex:
            assert spent+pending+cap<=LIMIT
            pending+=cap
        try:
            req=request.Request(url,headers={'Accept-Encoding':'identity','User-Agent':'PLAN-B-022/1.0'})
            try:
                resp=opener.open(req,timeout=80)
            except error.HTTPError as exc:
                resp=exc
            with resp:
                rec['status']=resp.status
                size=int(resp.headers.get('Content-Length','-1'))
                assert size<=cap and resp.headers.get('Content-Encoding','identity')=='identity'
                body=io.BytesIO()
                while rec['received']<cap:
                    assert elapsed()<9550
                    try:
                        b=resp.read1(min(262144,cap-rec['received']))
                    except http.client.IncompleteRead as e:
                        rec['received']+=len(e.partial)
                        raise ConnectionError from None
                    if not b:
                        break
                    rec['received']+=len(b)
                    body.write(b)
                if size>=0 and size!=rec['received']:
                    raise ConnectionError
                if size<0 and rec['received']==cap:
                    raise ValueError('cap')
                if resp.status in [301,302,303,307,308]:
                    url=parse.urljoin(url,resp.headers['Location'])
                    continue
                if resp.status!=200:
                    raise ConnectionError
                return body.getvalue()
        except (OSError,error.URLError,http.client.HTTPException) as exc:
            rec['error']=type(exc).__name__
            raise ConnectionError from None
        finally:
            with mutex:
                pending-=cap
                spent+=rec['received']
                log(P/'traffic.jsonl',rec)
    raise ValueError('too many redirects')

def acquire(tag,path,url,cap,digest=None):
    if path.exists():
        assert digest and sha(path)==digest
        return
    for trial in range(3):
        try:
            b=stream(url,tag,cap)
            break
        except ConnectionError:
            if trial==2:
                raise ConnectionError(tag) from None
            time.sleep(2**trial)
    if digest and hashlib.sha256(b).hexdigest()!=digest:
        put(P/'mismatch'/tag,b)
        raise ValueError('digest mismatch '+tag)
    put(path,b)
    path.chmod(stat.S_IREAD)
