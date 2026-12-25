"""Verify independent cost-constrained solutions before copying the public set."""
from store import *
import shutil
from rebuild import build,encode


def compare(out,ref):
    for c,a in ref['cells'].items():
        def rows(k):
            return [v for v in out[k] if v['cell']==c]
        def compare_group(t,label):
            for k,v in a['acc'].get(label,{}).items():
                if '_tau' not in k:
                    assert t[k]==v,(c,label,k)
        def compare_point(t,label):
            b = a['mixes'][label]
            assert t['best']==b['best'] and t['GQ']==b['simple']
            assert str(t['J'])==b['J'] and str(t['A'])==b['A']
        d, = rows('decision')
        compare_group(d,'all')
        compare_point(d,'all')
        for t in rows('strata'):
            k = ('' if t['kind']=='side' else t['kind'])+str(t['value'])
            compare_group(t,k)
            if t['kind']=='side':
                compare_point(t,k)
        for t in rows('question_pairs'):
            compare_group(t,t['qid'])
        for t in rows('leave_one_out'):
            compare_point(t,'omit'+t['excluded'])
        points = {}
        for t in rows('mixtures'):
            points.setdefault(t['subset'],{})[t['point']] = [str(t[k]) for k in ('pG','pF','pQ','Z','X','slack')]
        assert len(points)==33
        for k,mix in a['mixes'].items():
            assert points[k]==mix['points'],(c,k)
        assert a['gate']==[d[k+'_ok'] for k in ('J','A','sideA','sideB','loo')]
        assert str(d['min_curve'])==a['least'][0]
        assert a['envelope']=={t['f']:[str(t[m]) for m in 'GFRQ'] for t in rows('envelope')}
        assert next(t['f'] for t in rows('envelope') if t['worst'])==' '.join(a['least'][1])
        for t in rows('summary'):
            for k in 'V Z W X T30'.split():
                assert a['quant'][t['method']+'_'+k]==[t[k+'_p'+p] for p in ('50','95','99')]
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
    print('All mixtures, envelope, quantiles and gates matched',len(files),now())
