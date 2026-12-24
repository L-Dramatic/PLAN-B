"""Compare independent integer totals and exact decisions before publication."""
import shutil
from store import *
from rebuild import build
from fractions import Fraction as F


def compare(out,ref):
    for s in out['summary']:
        for k,v in ref[s['method']].items():
            if k=='quantiles':
                check(v==[s['p'+str(x)] for x in (50,90,95,99)],'nearest rank')
            else:
                check(s[k]==v,'summary',k)
    for x in out['strata']+out['question_pairs']:
        k = (x['group'] if x['group'] not in ('qid','all') else '')+str(x['value'])
        stats = ref['groups'].get(k,[0]*14)
        check(stats==[x['rows'],x['gain'],x['positive'],x['zero']]+
              [x[m+'_'+a] for m in MODES for a in 'TW'],'groups',k)
        if stats[8]:
            check(F(100*stats[1],stats[8])==x['R'] and abs(100*stats[1]/stats[8]-x['R_display'])<=1e-10,'rate')
    for x in out['leave_one_out']:
        check(str(x['R'])==ref['loo'][x['excluded']],'loo')
    d, = out['decision']
    check(str(d['R'])==ref['R'] and str(d['rest195_R'])==ref['rest'] and
          [x['qid'] for x in out['question_pairs'][:5]]==ref['top'] and
          all(d[k]==v for k,v in ref['criteria'].items()) and d['passed']==all(ref['criteria'].values()),'gate')


if __name__=='__main__':
    guard('tests','input','schedule','scored','verify')
    out = build(P)
    compare(out,read(P/'verified.json')['ref'])
    files = list(sorted((P/'repeat').glob('*.csv')))
    for name,rows in out.items():
        file = P/(name+'.csv')
        write(file,rows)
        files.append(file)
    seal('release',files+[P/'verify.lock.json'])
    for file in files:
        dst = R/file.relative_to(P)
        dst.parent.mkdir(exist_ok=True)
        check(not dst.exists(),'no overwrite',dst)
        shutil.copyfile(file,dst)
        check(sha(file)==sha(dst),'copy')
    print('Verified release',now(),out['decision'])
