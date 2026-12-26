"""Freeze direct and independent totals, reconstruct from anonymous shards before release."""
from lock16 import *
import rebuild
from analysis16 import direct,counts,score_tables,breakdown,support


def result(stage):
    guard(stage+'_score')
    rows = read(P/(stage+'_scores.json'))
    one = direct(rows)
    f = P/(stage+'_direct.json')
    save(f,one)
    seal(stage+'_direct',[f],stage+'_score')
    two = counts.compute(read(P/(stage+'_scores.json')))
    g = P/(stage+'_counts.json')
    save(g,two)
    seal(stage+'_counts',[g],stage+'_direct')
    assert one==two
    out = score_tables(stage,rows,one)
    breakdown(stage,rows,one,out)
    out['support'] = [dict(stage=stage,**x) for x in support(rows)]
    files = []
    size = 2000 if stage=='D' else 1500
    for i,name in enumerate(rebuild.blocks(stage)):
        part = rows[size*i:size*(i+1)]
        file = P/'repeat'/(name+'.csv')
        put(file,rebuild.encode(part))
        files.append(file)
    for k,t in out.items():
        file = P/(stage+'_'+k+'.csv')
        put(file,rebuild.encode(t))
        files.append(file)
    seal(stage+'_tables',files,stage+'_counts')
    assert rebuild.verify(P,stage)==out['decision'][0]['passed']
    status = P/(stage+'_status.json')
    save(status,out['decision'][0])
    seal(stage+'_rebuild',[status],stage+'_tables')
    release = []
    for f in files:
        dest = R/f.relative_to(P)
        put(dest,f.read_bytes())
        assert digest(dest)==digest(f)
        release.append(dict(file=f.relative_to(P).as_posix(),sha256=digest(f),rows=len(f.read_bytes().splitlines())-1,bytes=f.stat().st_size))
    manifest = P/(stage+'_release.json')
    save(manifest,release)
    assert rebuild.verify(R,stage)==read(status)['passed']
    seal(stage+'_pass' if read(status)['passed'] else stage+'_stop',[manifest],stage+'_rebuild')
    print(read(status))


if __name__=='__main__':
    result(sys.argv[1])
