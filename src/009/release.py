"""Public allowlist and comparison with independent totals."""
import shutil,re
from fractions import Fraction as F
from store import *
from rebuild import build

if __name__=='__main__':
    guard('tests','input','states','training','actions','result','independent')
    ref = read(P/'independent.json')
    dst = P/'public'
    dst.mkdir()
    files = []
    for folder,name in [('pilot','pilot'),('repeat','outcome')]:
        path = dst/folder
        path.mkdir()
        data = read(P/(name+'.json'))
        assert len(data)==40000
        for x in data:
            assert re.fullmatch('[0-9a-f]{16}',x['qid']) and x['side'] in ('A','B')
            for k,v in x.items():
                if k not in ('qid','side','kind','h'):
                    assert re.fullmatch('-?[0-9]+(/[0-9]+)?',str(v))
        for j in range(20):
            f = path/f'f{j//4}-b{j%4}.csv'
            write(f,data[j*2000:j*2000+2000])
            files.append(f)
    out = build(dst)
    groups = [('all',out['summary'][0])]
    groups += [(x['group']+str(x['value']),x) for x in out['folds']]
    groups += [(x['qid'],x) for x in out['question_pairs']]
    groups += [(f"batch{x['fold']}_{x['seed']}{x['side']}",x) for x in out['batches']]
    check(len(groups)==len(ref['totals'])==1212,'groups')
    for k,x in groups:
        check(all(F(v)==x[name] for name,v in ref['totals'][k].items()),'group',k)
        expected = 100*(F(ref['totals'][k]['yD'])-F(ref['totals'][k]['yS']))/x['n']
        check(expected==x['delta'] and abs(float(expected)-x['delta_pp'])<=1e-10,'display')
    for r in out['baselines']:
        y = F(ref['totals']['all' if r['side']=='all' else 'side'+r['side']]['y'+r['method']])
        check(y==r['correct'] and abs(r['pct']-float(y*100/r['rows']))<=1e-10,'baseline')
    for x in out['leave_one_out']:
        z = F(ref['loo'][x['excluded']])
        check(x['delta']==z and abs(x['delta_pp']-float(z))<=1e-10,'loo')
    verdict, = out['decision']
    check(verdict['delta']==F(ref['delta']) and verdict['passed']==ref['passed'] and
          all(verdict[k]==v for k,v in ref['tests'].items()),'verdict')
    for k,rows in out.items():
        f = dst/(k+'.csv')
        write(f,rows)
        files.append(f)
    seal('release',files+[P/'independent.lock.json'])
    for f in files:
        target = R/f.relative_to(dst)
        target.parent.mkdir(exist_ok=True)
        check(not target.exists(),'do not overwrite')
        shutil.copyfile(f,target)
        check(sha(f)==sha(target),'copy')
    print('Independent pass',now(),verdict)
