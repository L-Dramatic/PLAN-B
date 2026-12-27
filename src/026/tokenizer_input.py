"""Fetch only the pinned tree and tokenizer. TLS, no credentials, no global cache writes."""
import datetime, hashlib, http.client, json, ssl, time
from pathlib import Path
from urllib.parse import urljoin,urlsplit

P=Path('.private/026')
REV='8faed761d45a263340a0528343f099c05c9a4323'
BASE='https://huggingface.co/'
MODEL='Qwen/Qwen2.5-1.5B'
PATHS={'tree':BASE+'api/models/'+MODEL+'/tree/'+REV,
       'tokenizer.json':BASE+MODEL+'/resolve/'+REV+'/tokenizer.json'}
LOG=P/'network.jsonl'

def now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()

def events():
    return [json.loads(line) for line in LOG.read_text().splitlines()] if LOG.exists() else []

def log(**fields):
    with LOG.open('a',encoding='utf8') as fp:
        print(json.dumps(dict(time=now(),**fields)),file=fp,flush=True)

def fetch(key):
    path=P/key
    if path.exists():
        log(file=key,action='cache')
        return path.read_bytes()
    for attempt in range(1+sum(e['action']=='attempt' and e['file']==key for e in events()),3):
        url=PATHS[key]
        log(file=key,action='attempt',attempt=attempt)
        try:
            for hop in range(6):
                u=urlsplit(url)
                assert u.scheme=='https' and not u.username and u.port in (None,443)
                assert u.hostname=='huggingface.co' or u.hostname.endswith(('.huggingface.co','.hf.co'))
                cap=(32<<20)-sum(x.get('bytes',0) for x in events())
                assert cap>0
                con=http.client.HTTPSConnection(u.hostname,timeout=45,context=ssl.create_default_context())
                status=None
                b=bytearray()
                try:
                    con.request('GET',u.path+('?'+u.query if u.query else ''),headers={
                        'Accept-Encoding':'identity','User-Agent':'PLAN-B/026'})
                    r=con.getresponse()
                    status=r.status
                    assert r.length is None or r.length<=cap
                    while len(b)<cap:
                        part=r.read1(min(65536,cap-len(b)))
                        if not part:
                            break
                        b.extend(part)
                    if r.length or len(b)==cap:
                        raise OSError('incomplete transfer')
                    if r.status in (301,302,303,307,308):
                        url=urljoin(url,r.getheader('Location'))
                        continue
                    if status!=200:
                        raise OSError('unavailable')
                finally:
                    con.close()
                    log(file=key,action='response',attempt=attempt,hop=hop,host=u.hostname,status=status,bytes=len(b))
                with path.open('xb') as out:
                    out.write(b)
                return bytes(b)
            raise OSError('redirect limit')
        except (OSError,http.client.HTTPException) as ex:
            log(file=key,action='failure',error=type(ex).__name__)
            if attempt==1:
                time.sleep(4)
    raise RuntimeError('attempt limit reached: '+key)

def check(tree,b):
    item,=[e for e in json.loads(tree) if e['path']=='tokenizer.json']
    assert item['type']=='file' and len(b)==item['size']
    sha=hashlib.sha256(b).hexdigest()
    blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
    if item.get('lfs'):
        assert item['lfs']['oid']==sha
    else:
        assert item['oid']==blob
    return dict(tree_sha256=hashlib.sha256(tree).hexdigest(),revision=REV,bytes=len(b),sha256=sha,blob=blob,
                kind='LFS' if item.get('lfs') else 'Git',paths=PATHS)

if __name__=='__main__':
    assert __debug__
    tree=fetch('tree')
    row,=[x for x in json.loads(tree) if x['path']=='tokenizer.json']
    assert row['size']<=(32<<20)-sum(x.get('bytes',0) for x in events())
    print(check(tree,fetch('tokenizer.json')))
