"""Check every independent reduction and seal the public derivatives."""
import shutil
from store import *
from rebuild import build,encode


def compare(out,stats):
    for a in out['decision']:
        c = a['cell']
        s = stats[c]
        assert a['below']==s['excluded'] and str(a['critical'])==s['critical']
        assert a['stable_possible']==s['stable_possible']
        for label in ('subsets','strata'):
            rows = [x for x in out[label] if x['cell']==c]
            assert len(rows)==(33 if label=='subsets' else 35)
            for x in rows:
                if label=='subsets':
                    truth = s['results'][x['subset']]
                else:
                    truth = s['groups'].get(x['value'],{'rows':0})
                for k,v in truth.items():
                    assert str(x[k])==str(v),(c,label,k)
        for kind in ('n','qid'):
            group = [x for x in out['strata'] if x['cell']==c and x['kind']==kind]
            for k in ('rows','D','dv','dx','dz','fast','tie','slow','offset','reverse'):
                assert sum(x[k] for x in group)==a[k]


if __name__=='__main__':
    guard('aggregate')
    tables = build(P)
    compare(tables,read(P/'stats.json'))
    files = sorted((P/'repeat').glob('*.csv'))
    for name,rows in tables.items():
        f = P/(name+'.csv')
        write(f,rows)
        assert f.read_bytes()==encode(rows)
        files.append(f)
    assert len(files)==20
    seal('release',files)
    for f in files:
        dst = R/f.relative_to(P)
        dst.parent.mkdir(exist_ok=True)
        assert not dst.exists()
        shutil.copyfile(f,dst)
        assert sha(dst)==sha(f)
    print('Matched 132 subset solutions and 140 decompositions',now())
