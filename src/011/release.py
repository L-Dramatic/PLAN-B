"""Release only after concordance of private and public computations."""
import shutil
from store import *
from rebuild import build,encode


def compare(tables,ref):
    for c,a in ref['cells'].items():
        def rows(k):
            return [t for t in tables[k] if t['cell']==c]
        def match(t,key):
            assert [t[k] for k in a['keep']]==a['sums'].get(key,[0]*len(a['keep']))
        s, = rows('summary')
        match(s,'all')
        for t in rows('strata'):
            match(t,('' if t['group'] in ('side','filter') else t['group'])+str(t['value']))
        assert [q['qid'] for q in rows('question_pairs')]==a['order']
        for t in rows('question_pairs'):
            match(t,t['qid'])
        for t in rows('leave_one_out'):
            assert str(t['R'])==a['loo'][t['excluded']]
        for k,v in a['ranks'].items():
            assert v==[s[(k+'_T' if k in 'PG' else k)+'_p'+str(p)] for p in (50,90,95,99)]
        u, = rows('uniform_test')
        assert a['cross']==[u[i+'_'+j] for i in ('fast','equal') for j in ('fast','equal','slow')]
        for t in rows('envelope'):
            assert [str(t['R_min']),t['f'],t['vertices']]==a['envelope'][str(t['r'])]
        d, = rows('decision')
        assert str(d['R'])==a['R'] and str(d['rest_R'])==a['rest']
        assert [d[k] for k in ['magnitude','sideA','sideB','coverage','deletion']]==a['gates']
        if c=='H4':
            assert d['primary_pass']==a['primary'] and d['system']==ref['system']


if __name__=='__main__':
    guard('aggregate')
    tables = build(P)
    compare(tables,read(P/'aggregate.json'))
    files = sorted((P/'repeat').glob('*.csv'))
    for k,v in tables.items():
        dest = P/(k+'.csv')
        write(dest,v)
        assert encode(v)==dest.read_bytes()
        files.append(dest)
    seal('release',files)
    for f in files:
        dst = R/f.relative_to(P)
        dst.parent.mkdir(exist_ok=True)
        assert not dst.exists()
        shutil.copyfile(f,dst)
        assert sha(dst)==sha(f)
    print('Checked release',len(files),now())
