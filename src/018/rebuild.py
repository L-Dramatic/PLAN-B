"""Read-only, public-only. Independent means, supporting lines and frontier audit."""
from fractions import Fraction as F
from pathlib import Path
from collections import defaultdict
from itertools import product
from tables import parse,csv_bytes
import optimize


def audit(rows,outputs,ws):
    # Reassemble aggregates without fit() and price candidates from supports.
    acc = defaultdict(int)
    sizes = {}
    for r in rows:
        q,h,i,a = r['qid'],r['h'],r['sid'],r['action']
        sizes[q] = r['target']
        for name in ('all',r['target'],q):
            for k in ('delta','clean','extra','stop','first_work'):
                acc[name,h,a,i,k] += r[k]
    assert len(outputs['summary'])==64 and len(outputs['states'])==640
    den = {r['action']:r['D'] for r in rows}
    scopes = {}
    for t in outputs['summary']:
        scope = t['scope']
        label = scope if scope in ('H','A') else 'all'
        n = 59 if scope in sizes else 30 if scope in ('H','A') else 60
        sums = {}
        base = F(0)
        for s in outputs['states']:
            if s['scope']!=scope:
                continue
            a,h = s['action'],s['h']
            def avg(i,k):
                v = acc[label,h,a,i,k]-(acc[scope,h,a,i,k] if scope in sizes else 0)
                return F(v,n*den[a]*(1 if k in ('extra','first_work') else 840))
            val,w = max((avg(i,'clean' if scope=='clean' else 'delta'),(-abs(2*v-1),v)) for i,v in ws.items())
            assert val==s['gain'] and w[1]==s['w'] and s['cost']==avg(s['sid'],'extra')
            sums[h,a] = s['cost'],val
            if a=='R':
                base += avg(s['sid'],'stop')
        # Enumerate and compare the support difference at the reported certificate.
        keys = ['4','31','22','211','1111']
        W = next(row for row in outputs['witness'] if row['scope']==scope)
        x,y = W['x'],W['y']
        def choices(chars):
            for code in product(chars,repeat=5):
                c = {'R':F(0),'S':F(0)}
                g = F(0)
                for h,k in zip(keys,code):
                    if k!='O':
                        cost,value = sums[h,k]
                        c[k] += cost
                        g += value
                yield ''.join(code),(c['R'],c['S'],g)
        lists = {k:dict(choices(s)) for k,s in [('M','ORS'),('R','OR'),('S','OS')]}
        lists['Mix'] = {**lists['R'],**lists['S']}
        def sup(k):
            return max(g-x*r-y*s for r,s,g in lists[k].values())
        assert t['U_pp']==100*(sup('M')-sup('Mix')) and W['O']==base
        scopes[scope] = lists,base
    # All published single-budget points have feasible mixtures. Independently
    # verify every segment is concave and dominates every pure policy.
    buckets = defaultdict(list)
    for r in outputs['curves']:
        rho,k,scope = r['rho'],r['kind'],r['scope']
        pts,base = scopes[scope]
        weights = [(pts[k][code],F(w)) for code,w in (v.split('@') for v in r['mixture'].split('|'))]
        assert sum(w for p,w in weights)==1 and min(w for p,w in weights)>=0
        assert all(r[col]==sum(p[i]*w for p,w in weights) for i,col in enumerate(('R','S','gain')))
        assert r['accuracy']==base+r['gain'] and r['R']+rho*r['S']<=r['budget']
        buckets[scope,rho,k].append((r['budget'],r['gain']))
    for (scope,rho,k),points in buckets.items():
        lines = []
        for (x,y),(a,b) in zip(points,points[1:]):
            slope = (b-y)/(a-x)
            assert slope>=0 and (not lines or lines[-1][0]>=slope)
            lines.append((slope,y-x*slope))
        lines.append((F(0),points[-1][1]))
        assert points[0][0]==0
        for r,s,v in scopes[scope][0][k].values():
            assert all(v<=m*(r+rho*s)+b for m,b in set(lines))
    for t in outputs['summary']:
        for rho,k in zip((F(17,40),F(1)),('J17_pp','J1_pp')):
            a,b = [dict(buckets[t['scope'],rho,u]) for u in ('M','Mix')]
            assert a.keys()==b.keys() and t[k]==100*max(a[x]-b[x] for x in a)
    all_,_,_,clean,*loo = outputs['summary']
    expected = 'stop' if 2*all_['U_pp']<1 else 'discuss' if 4*all_['J17_pp']>=1 and all(
        v['J17_pp']>0 for v in [clean,*loo]) else 'pause'
    assert outputs['decision'][0]['verdict']==expected


def rebuild(root):
    rows = parse((root/'ledger.csv').read_text(encoding='utf8'))
    ws = {r['sid']:r['w'] for r in rows}
    assert len(ws)==len(set(ws.values()))==25 and min(ws.values())==0 and max(ws.values())==1
    outputs = optimize.compute(rows,ws)
    audit(rows,outputs,ws)
    for k,v in outputs.items():
        assert (root/(k+'.csv')).read_bytes()==csv_bytes(v),k
    print('Exact reconstruction:',len(outputs),'tables,',len(rows),'records,',outputs['decision'][0]['verdict'])
    return outputs


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    rebuild(Path('reports/018'))
