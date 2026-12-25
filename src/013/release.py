"""Compare row-selected sums and enumerated pairs against bucket sums and hulls."""
from store import *
import shutil
from rebuild import build,encode


def compare(out,ref):
    for c,a in ref['cells'].items():
        def rows(k):
            return [v for v in out[k] if v['cell']==c]
        d, = rows('decision')
        assert [d[k] for k in ('magnitude','sideA','sideB','delete')]==a['tests']
        assert str(d['worst'])==a['worst'] and str(d['loo_min'])==a['loo']
        assert len(rows('policies'))==71 and len(a['points'])==73
        for item in rows('policies')+[t for t in rows('risk') if t['group']=='all' and t['name'] in ('R','D_R')]:
            assert [item[f] for f in ('X','Z','tau1','tau2','tau3','tau4','over')]==a['points'][item['name']]
        assert len(rows('mixtures'))==133 and len(rows('envelope'))==8
        for t in rows('mixtures')+rows('envelope'):
            point = a['envelope'][t['f']] if 'f' in t else a['mixes'][t['subset']][t['level']]
            for k,v in point.items():
                assert str(t[k])==str(v),(c,t.get('subset'),t.get('level'),k)
        if c=='H4':
            assert d['primary']==ref['primary'] and d['follow']==ref['follow']


if __name__=='__main__':
    guard('aggregate')
    out = build(P)
    compare(out,read(P/'stats.json'))
    files = sorted((P/'repeat').glob('*.csv'))
    for name,rows in out.items():
        path = P/(name+'.csv')
        write(path,rows)
        assert path.read_bytes()==encode(rows)
        files.append(path)
    seal('release',files)
    for f in files:
        dst = R/f.relative_to(P)
        dst.parent.mkdir(exist_ok=True)
        assert not dst.exists()
        shutil.copyfile(f,dst)
        assert sha(dst)==sha(f)
    print('Matched 532 mixtures and 32 vertex solutions',len(files),now())
