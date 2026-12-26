"""Recompute totals from private independent ledgers, using the restored old cap."""
from store import *
from collections import Counter,defaultdict
from fractions import Fraction as F
import gzip


def reduce(c,ref):
    groups = defaultdict(Counter)
    for _,name in blocks(c):
        with gzip.open(P/(name+'.audit.gz')) as stream:
            for line,x in zip(stream,records(LAST/'repeat'/(name+'.csv')),strict=True):
                key,_,o,q,r,g = json.loads(line)
                assert all(str(v)==x[k] for k,v in zip(KEY,key))
                w = o['W']
                vk = max(o['ends'])
                vq = max(q['ends'])
                u = int(x['R_X'])
                n = o['n']
                dx = o['X']-u
                dv = max(r)-vk
                dz = dx-4*dv
                item = dict(rows=1,W=w,G=4*max(g)+w,Z_R=4*max(r)+w+u,X_R=u,X_K=o['X'],
                            V_K=vk,V_Q1=vq,V_R=max(r),D=vk-vq,dv=dv,dx=dx,dz=dz,
                            fast=int(dz<0),tie=int(dz==0),slow=int(dz>0),
                            offset=int(dv>0 and dx>=4*dv),reverse=int(dv>0 and dx>4*dv))
                band = next(s for b,s in zip([4,8,16,31,32],['4','5-8','9-16','17-31','32']) if n<=b)
                for k in ('all',key[3],key[1],band):
                    groups[k].update(item)
    results = {}
    for k,b in ref['groups'].items():
        if k.startswith('omit'):
            t = groups['all'].copy()
            t.subtract(groups[k[4:]])
        else:
            t = groups[k].copy()
        assert t['G']==b['G'] and t['Z_R']==b['R'] and t['X_R']==b['cap']
        B = F(b['Z'])
        t['L_K'] = 4*t['V_K']+t['W']
        t['Z_K'] = t['L_K']+t['X_K']
        assert t['Z_K']-t['Z_R']==t['dz']
        G = t['G']
        Lq = 4*t['V_Q1']+t['W']
        results[k] = dict(t,B=B,U_K=(B-t['L_K'])/G,U_R=(B-t['Z_R']+t['X_R'])/G,
                          U_Q1=(B-Lq)/G,J_K=(B-t['Z_K'])/G,within=t['X_K']<=t['X_R'])
    t = results['all']
    assert 4*t['V_Q1']+t['W']==ref['L_Q1']
    cut = (100*(t['B']-ref['L_Q1'])-t['G'])/400
    excluded = 100*(t['B']-t['L_K'])<t['G']
    assert (t['D']>cut)==excluded
    if c=='H4':
        assert cut==F(202588632471537,289864600) and (t['D']>=698908)==excluded
    return dict(groups=groups,results=results,critical=cut,excluded=excluded,
                stable_possible=all(v['U_K']>0 for k,v in results.items() if k!='all'))


if __name__=='__main__':
    guard('verify')
    base = read(P/'paired.json')
    stats = {c:reduce(c,base[c]) for c in CELLS}
    save(P/'stats.json',stats)
    seal('aggregate',[P/'stats.json'])
    print('statistics sealed',now())
