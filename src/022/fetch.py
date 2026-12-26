from access import *
from concurrent.futures import ThreadPoolExecutor

def manifest():
    _,pinned=pins()
    for k,v in pinned.items():
        assert sha(P/'upstream'/k)==v
    assert sha(P/'upstream/README.md')==read(P/'card.json')['sha256']
    data=read(P/'upstream/checksums/data.json')
    byname={r['path'][8:]:r for r in data['files'] if r['path'].startswith('math/t1/') and r['path'][8:] in A+B}
    assert len(byname)==243
    for names,size in [(A[:-1],691385400),([TEACH],31621190),(B[::2],80439582),(B[1::2],122686488)]:
        assert sum(byname[k]['bytes'] for k in names)==size
    for n,r in byname.items():
        assert re.fullmatch('[a-f0-9]{64}',r['sha256'])
        if n.startswith('rollouts/'):
            assert r['rows']==row_count(int(Path(n).stem))
        elif n not in B[::2]:
            assert r['rows']==10897
    return byname

def row_count(step):
    return {23:1023,26:1023,106:1023,213:1023,53:1013,55:1015}.get(step,1024)

def fetch(side):
    cfg=guard('freeze' if side=='A' else 'actions')
    names=A if side=='A' else B
    if side=='B':
        assert read(P/'support.json')['passed']
    records=manifest()
    assert records==cfg['manifest']
    def one(name):
        r=records[name]
        p=raw(name)
        start=now()
        cached=p.exists()
        assert r['path']=='math/t1/'+name
        acquire(r['path'],p,ROOT+r['path'],r['bytes']+65536,r['sha256'])
        h=sha(p)
        assert h==r['sha256'] and p.stat().st_size==r['bytes']
        with p.open('rb') as f:
            n=sum(1 for line in f if line.strip())
        assert 'rows' not in r or r['rows']==n
        log(P/(side+'.access'),dict(name=name,begin=start,rows=n,bytes=r['bytes'],sha256=h,cached=cached))
        return dict(**r,observed=n,actual=h,size=p.stat().st_size)
    out={names[0]:one(names[0])}
    print('pilot',now(),side,spent,flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for start in range(1,len(names),12):
            budget()
            batch=names[start:start+12]
            out.update(zip(batch,pool.map(one,batch),strict=True))
            print(side,len(out),total(),now(),flush=True)
    if side=='A':
        assert sum(out[k]['observed'] for k in A[:-1])==239592
    else:
        assert all(out[k]['observed']==read(P/'support.json')['positive'] for k in B[::2])
    save(P/(side+'.json'),out)
    lock(side,[side+'.json',side+'.access']+['raw/'+n for n in names],'freeze' if side=='A' else 'actions')

if __name__=='__main__':
    assert sys.argv[1] in ('fetchA','fetchB')
    fetch(sys.argv[1][-1])
