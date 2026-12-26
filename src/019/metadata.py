from common import *
from transport import get,traffic
import re,shutil,io

if __name__=='__main__':
    buf = io.BytesIO()
    get(f'https://huggingface.co/api/datasets/{REPO}/revision/{REV}?blobs=true','metadata',buf,8*2**20)
    info = json.loads(buf.getvalue())
    assert info['sha']==REV and info['id']==REPO
    assert not info.get('private') and not info.get('gated') and not info.get('disabled')
    files = {}
    for s in STEPS:
        key = f'data/step-{s:04d}.parquet'
        v, = [r for r in info['siblings'] if r['rfilename']==key]
        obj = v['lfs']
        assert v['size']==obj['size']>0 and re.fullmatch('[0-9a-f]{64}',obj['sha256'])
        files[str(s)] = dict(path=key,size=v['size'],expected=obj['sha256'])
    assert [files[str(i)]['expected'] for i in (1,2)]==[
        '11102e7f5ac1b03e2c77839aca8fd7e1aab78db554e5f4ecfae017228338a999',
        'd6099698d4711fd141a868d180298f4907eb2ef6ecefd169040cbb9b914e7644']
    size = sum(v['size'] for v in files.values())
    assert len(set(v['expected'] for v in files.values()))==128
    assert traffic()+size<=MAX_HF and disk()+size<9*2**30 and shutil.disk_usage(P).free>10*2**30
    save(P/'manifest.json',dict(repo=REPO,revision=REV,body_sha256=hashlib.sha256(buf.getvalue()).hexdigest(),
         bytes=size,files=files,license=(info.get('cardData') or {}).get('license','unspecified')))
    print(len(files),size,traffic())
