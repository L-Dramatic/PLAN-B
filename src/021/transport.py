"""Fixed Hub origin. Explicit redirect and response-body accounting, no signed URLs logged."""
from common import *
from urllib import request,parse,error
import time,ssl,http.client
MAX_HF=1536*2**20
def category(tag):
    return 'model' if tag in ('config.json','model.safetensors') else 'wheel'



class Direct(request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


class Transient(Exception):
    pass


def traffic(kind):
    f = P/'traffic.jsonl'
    return sum(json.loads(r)['received'] for r in f.read_text().splitlines() if category(json.loads(r)['tag'])==kind) if f.exists() else 0


def record(r):
    with (P/'traffic.jsonl').open('a') as f:
        f.write(json.dumps(r)+'\n')


def stream(url,tag,file,maxsize):
    kind=category(tag)
    remain=(MAX_HF if kind=='model' else 768*2**20)-traffic(kind)
    assert remain>0
    opener = request.build_opener(Direct)
    for hop in range(6):
        u = parse.urlsplit(url)
        assert u.scheme=='https' and ((u.hostname=='huggingface.co' or u.hostname.endswith(('.huggingface.co','.hf.co'))) if kind=='model' else u.hostname in ['pypi.org','files.pythonhosted.org']) and not u.username
        req = request.Request(url,headers={'Accept-Encoding':'identity','User-Agent':'PLAN-B-research/021'})
        rec = dict(at=now(),tag=tag,hop=hop,received=0,status=0)
        try:
            try:
                resp = opener.open(req,timeout=45)
            except error.HTTPError as exc:
                resp = exc
            with resp:
                rec['status'] = resp.status
                redirect = resp.status in (301,302,303,307,308)
                cap = min(remain,maxsize if resp.status==200 else 2**20)
                declared = int(resp.headers.get('Content-Length','-1'))
                if declared>cap or resp.headers.get('Content-Encoding','identity')!='identity':
                    raise ValueError('size or encoding')
                while True:
                    if elapsed()>13180:
                        raise RuntimeError('time')
                    n = min(256*1024,cap-rec['received'])
                    if not n:
                        if declared==rec['received']:
                            break
                        raise ValueError('limit')
                    try:
                        block = resp.read1(n)
                    except http.client.IncompleteRead as exc:
                        rec['received'] += len(exc.partial)
                        raise Transient from None
                    if not block:
                        break
                    rec['received'] += len(block)
                    if resp.status==200:
                        file.write(block)
                remain -= rec['received']
                if declared>=0 and declared!=rec['received']:
                    raise Transient
                if redirect:
                    url = parse.urljoin(url,resp.headers['Location'])
                    continue
                if resp.status==429 or 500<=resp.status<600:
                    raise Transient
                if resp.status!=200:
                    raise PermissionError
                return rec['received']
        except (error.URLError,TimeoutError,ConnectionError,http.client.RemoteDisconnected,ssl.SSLEOFError) as exc:
            rec['error'] = type(getattr(exc,'reason',exc)).__name__
            raise Transient from None
        finally:
            record(rec)
    raise ValueError('redirect count')


def get(url,tag,file,limit):
    for i in range(3):
        budget()
        try:
            return stream(url,tag,file,limit)
        except Transient:
            print('transient',tag,i+1,flush=True)
            if i==2:
                raise
            time.sleep(3*2**i)
            file.seek(0)
            file.truncate()
