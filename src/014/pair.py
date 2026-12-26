"""Validate permutations and independently restore every old B3 before new replay."""
from collections import defaultdict
from fractions import Fraction as F
import numpy as np
import sys,subprocess
from store import *
sys.path.append('src/013')
from mix import LIB,route,solve


def pair(c):
    pool = read(OLD/(c+'.pool'))
    perm = (OLD/(c+'.bin')).read_bytes()
    ids = sorted(r['qid'] for r in pool)
    assert len(pool)==len(set(ids))==30 and len(perm)==384000
    for r in pool:
        assert len(r['d'])==len(r['answers'])==len(r['votes'])==128
        assert all(type(v)==int and v>0 for v in r['d'])
        assert all(type(x)==str for x in r['answers'])
        table = {}
        assert [table.setdefault(x,len(table)) for x in r['answers']]==r['votes']
    for seed in range(100):
        rng = np.random.RandomState(seed)
        for j in range(30):
            i = 128*(30*seed+j)
            assert bytes(rng.permutation(128).astype('uint8'))==perm[i:i+128]
    totals = defaultdict(lambda:defaultdict(lambda:[0,0]))
    lower = 0
    for b,name in blocks(c):
        old = records(LAST/'repeat'/(name+'.csv'))
        ref = records(REF/'repeat'/(name+'.csv'))
        expected = [(c,q,str(k),s) for q in ids for k in range(25*b,25*b+25) for s in 'AB']
        for x,y,key in zip(old,ref,expected,strict=True):
            assert tuple(x[k] for k in KEY)==tuple(y[k] for k in KEY)==key
            assert x['n']==y['n'] and x['W']==y['W'] and x['verified']=='1'
            row = {**x,**y}
            d = int(y['d'])
            lower += 4*int(y['Q1_V'])+int(y['W'])
            for policy in LIB+['R']:
                source = route(policy,d)
                cost,time = int(row[source+'_X']),int(row[source+'_Z'])
                for group in ['all',y['side'],y['qid']]:
                    t = totals[group][policy]
                    t[0] += cost
                    t[1] += time
    groups = {}
    for old in records(REF/'mixtures.csv'):
        if old['level']!='B3' or old['cell']!=c:
            continue
        group = old['subset']
        if group.startswith('omit'):
            v = {m:[x-y for x,y in zip(t,totals[group[4:]][m])] for m,t in totals['all'].items()}
        else:
            v = totals[group]
        cap = v['R'][0]
        point = solve(LIB,v,cap)
        point.update(G=v['G'][1],R=v['R'][1],cap=cap,J=(point['Z']-v['R'][1])/v['G'][1])
        assert all(str(value)==old[k] for k,value in point.items())
        groups[group] = point
    assert set(groups)=={'all','A','B'}|{'omit'+q for q in ids}
    if c=='H4':
        g = groups['all']
        assert (g['G'],g['R'],g['cap'],lower)==(1990216562,1919603200,10018942,1892535418)
        assert (g['i'],g['j'])==('D_Q1','M_F_Q1_Q1')
        assert (g['p'],g['q'])==(F(1172312,1449323),F(277011,1449323))
        assert g['J']==F(-3166759989640,1442233319143763)
    return dict(pool=sha(OLD/(c+'.pool')),permutation=sha(OLD/(c+'.bin')),
                permutations_matched=3000,keys=6000,groups=groups,L_Q1=lower)


if __name__=='__main__':
    guard('tests')
    subprocess.run([sys.executable,'-B','src/013/rebuild.py'],check=True)
    summary = {}
    for c in CELLS:
        budget()
        summary[c] = pair(c)
        print('restored',c,now(),flush=True)
    save(P/'paired.json',summary)
    seal('paired',[P/'paired.json'])
