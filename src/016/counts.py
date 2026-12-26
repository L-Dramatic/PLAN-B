"""Independent question / stratum counts. All fixed payoffs in half-correct units."""
from collections import Counter
from fractions import Fraction


def add(c,r,clean):
    c['size'] += 1
    c['bill'] += r['C4']
    e = r['yE']
    if r['yL']=='':
        c['common'] += e
        return
    l = e if clean and r['flag'] else r['yL']
    for j in ('E','L','I','S','G','R','T','U'):
        c[j] += (e+l if j=='U' else 2*[e,l][r[j]])
    for key in (r['h'],r['h']+str(r['u'])):
        c[key+'e'] += e
        c[key+'l'] += l
        c[key+('a' if r['C4']<32768 else 'b')] += l-e if r['C4']<32768 else e-l
        c[key+'n'] += 1


def solve(c):
    k = {j:Fraction(c[j],2)+c['common'] for j in 'TELURISG'}
    strata = {}
    for j in ['H','HU']:
        value = c['common']
        savings = 0
        for h in ['0011','0101','0110']:
            for u in ([''] if j=='H' else list('0123')):
                key = h+u
                a,b = c[key+'a'],c[key+'b']
                e,l = c[key+'e'],c[key+'l']
                assert l-e==a-b
                value += max(e,l)
                savings += min(a,b)
                strata[key] = (c[key+'n'],e,l,a,b,int(l>e))
        assert k['T']-value==savings
        k[j] = value
    best = max(v for j,v in k.items() if j!='T')
    return c['size'],c['bill'],k,strata,Fraction(100*(k['T']-best),c['size'])


def compute(rows):
    tables = {'all':Counter(),'clean':Counter()}
    questions = {}
    for r in rows:
        for scope in ['all','side'+r['side'],('fold'+str(r['fold']) if r['cell']=='D' else r['cell'])]:
            add(tables.setdefault(scope,Counter()),r,False)
        add(tables['clean'],r,True)
        add(questions.setdefault(r['qid'],Counter()),r,False)
    for key,c in questions.items():
        remaining = tables['all'].copy()
        remaining.subtract(c)
        tables['omit'+key] = remaining
    return {key:solve(c) for key,c in tables.items()}
