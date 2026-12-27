"""Only T1 GSM8K inputs enumerated in the byte-locked assignment."""
from pathlib import Path
import hashlib, json, re, sys, http.client, ssl, datetime as dt, time
from urllib.parse import quote
import os

P=Path('.private/025')
R=Path('reports/025')
TASK='a439b54bf2e058ebf292c87faa384a47c17e37eec23f14be568d05a69e0906f1'
REV='2bd66456403a55e5d8b2ea4e18717fd064142aaa'
START='2026-12-27T23:29:30+08:00'
ST=['Gemma-2-2B','LFM2.5-1.2B-Base','Qwen2.5-1.5B','SmolLM3-3B-Base']
METHOD={'T':'SFTtop1shuf','R':'DsftRand'}
EVAL=dict(num_repeats=8,temperature=0.7,top_p=1.0,seed=20260716,max_tokens=3072,dp_size=4,tp_size=1,verl_format=True)

def now():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat()

def guard():
    assert __debug__ and 0 <= time.time()-dt.datetime.fromisoformat(START).timestamp()<10800

def sha(b):
    return hashlib.sha256(b).hexdigest()

def dump(path,obj):
    path.write_bytes((json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode())

def whitelist():
    b=(R/'TASK.md').read_bytes()
    assert sha(b)==TASK
    spec={'docs/RESULTS.md':dict(blob='bb51917b45ac419a914629ca83b9e7c5ed47514e'),
          'evidence/registry.json':dict(blob='c95ad6bfe6acdf5220f26e0fea276b7b34527ddf',size=603652,
             sha256='d432862a8c7d73ab66da6ee7bbcda2eba550b03161dfc40f8da2fd2bd50e52fa')}
    for line in b.decode().splitlines():
        if '.yaml' in line and line.startswith('|'):
            f,key=re.findall(chr(96)+'([^'+chr(96)+']+)'+chr(96),line)
            spec['configs/math/t1/'+f]=dict(blob=key)
        if '.json.gz' in line and line.startswith('|'):
            _,s,m,f,key,_=map(str.strip,line.split('|'))
            spec['evidence/matrices/'+f.strip(chr(96))]=dict(sha256=key.strip(chr(96)),student=s,group=m)
    assert len(spec)==18 and [(v['student'],v['group']) for v in spec.values() if 'student' in v]==[(s,m) for s in ST for m in METHOD]
    return spec

def validate(f,b):
    expected=whitelist()[f]
    info=dict(blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),size=len(b),sha256=sha(b))
    assert all(info[k]==expected[k] for k in expected if k in info), 'digest/size mismatch'
    return info

def log(**kw):
    with (P/'access.jsonl').open('a',encoding='utf8') as out:
        print(json.dumps(dict(at=now(),**kw)),file=out,flush=True)

def events():
    f=P/'access.jsonl'
    return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []

def lock():
    obj=json.loads((R/'protocol.json').read_bytes())
    assert obj['whitelist']==whitelist()
    assert sha((R/'protocol.json').read_bytes())==(P/'freeze.sha256').read_text()
    for path,h in obj['frozen'].items():
        assert sha(Path(path).read_bytes())==h

def read(f):
    guard()
    if f not in whitelist():
        log(action='reject',file='outside-list')
        raise PermissionError('outside-list')
    if f.endswith('.gz'):
        if not (R/'protocol.json').exists():
            log(action='reject',file=f)
            raise PermissionError('not frozen')
        lock()
    dest=P/'raw'/f
    assert dest.resolve().is_relative_to((P/'raw').resolve()) and (P/'raw').resolve().parent==P.resolve()
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        log(action='cache-open',file=f)
        b=dest.read_bytes()
        log(action='cache-ok',file=f,**validate(f,b))
        return b
    past=events()
    left=8388608-sum(x.get('bytes',0) for x in past)
    previous=[x for x in past if x['file']==f and x['action']=='start']
    for retry in range(len(previous),2):
        guard()
        host='api.github.com' if retry else 'raw.githubusercontent.com'
        path=('/repos/vashistht/rollout_reuse/contents/'+quote(f)+'?ref='+REV if retry
              else '/vashistht/rollout_reuse/'+REV+'/'+quote(f))
        chunks=bytearray()
        status=None
        con=http.client.HTTPSConnection(host,timeout=25,context=ssl.create_default_context())
        assert left>0
        log(action='start',file=f,host=host,attempt=retry+1)
        try:
            con.request('GET',path,headers={'Accept':'application/vnd.github.raw+json' if retry else '*/*',
                         'Accept-Encoding':'identity','User-Agent':'PLAN-B-025'})
            res=con.getresponse()
            status=res.status
            cap=min(2**20,left)
            if res.length is not None and res.length>cap:
                raise ValueError('response too large')
            while len(chunks)<cap:
                part=res.read1(min(32768,cap-len(chunks)))
                if not part:
                    break
                chunks.extend(part)
            if status!=200 or res.length or len(chunks)>=cap:
                raise OSError('incomplete or failed transfer')
        except (OSError,http.client.HTTPException) as ex:
            log(action='failure',file=f,status=status,error=type(ex).__name__,bytes=len(chunks))
            left-=len(chunks)
            if retry:
                raise
            continue
        finally:
            con.close()
        b=bytes(chunks)
        log(action='response',file=f,status=status,bytes=len(b),sha256=sha(b))
        info=validate(f,b)
        with dest.open('xb') as out:
            out.write(b)
        log(action='verified',file=f,**info)
        return b
    raise RuntimeError('no attempts left')

if __name__=='__main__':
    assert sys.argv[1:]==['metadata']
    for f in whitelist():
        if not f.endswith('.gz'):
            print(f,len(read(f)),flush=True)
