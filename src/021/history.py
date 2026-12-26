"""Digest checks only. No record projection."""
from common import *
import re,subprocess


def history():
    pins = dict(re.findall(r'`([\w./]+)` \| `([0-9a-f]{64})`',(R/'TASK.md').read_text('utf8')))
    assert len(pins)==8
    for k,v in pins.items():
        f = Path('reports')/k
        assert sha(f)==v==hashlib.sha256(subprocess.check_output(['git','show',BASE+':'+f.as_posix()])).hexdigest()
    info = read(PUB/'inputs.json')
    assert info['revision']==REV and info['repo']==REPO and info['status']=='complete'
    for name in ['inputs','binding']:
        assert sha(OLD/(name+'.lock.json'))==info['locks'][name]['sha256']
    cached = read(OLD/'inputs.lock.json')['files']
    expected = read(OLD/'binding.lock.json')['files']['binding.bin']
    assert sha(OLD/'binding.bin')==expected=='84f2e63d9b13bc08a22ff2cfaecb199afe125e984475eee44eabd92e287a9607'
    files = {}
    for s,r in zip(STEPS,info['files'],strict=True):
        name = f'data/step-{s:04d}.parquet'
        assert r['revision']==REV and r['path']==name and r['status']=='verified'
        assert sha(OLD/name)==r['expected']==r['actual']==cached[name]
        assert (OLD/name).stat().st_size==r['size']
        files[name] = r['actual']
    return dict(pins=pins,binding=expected,files=files)


if __name__=='__main__':
    t = history()
    print(len(t['pins']),len(t['files']),now())
