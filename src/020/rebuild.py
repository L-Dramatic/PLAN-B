"""Public-only audit. Compute the statistics independently, then compare
all regenerated reports with their serialized versions."""
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
import csv,hashlib,json
import metrics as main

NA = 'NA'


def read(root,name):
    with (root/name).open(encoding='utf8') as f:
        for row in csv.DictReader(f):
            yield {k:v if k in ('cat','cell','mode','reason','qid','side') else int(v) for k,v in row.items()}


def mean(t):
    t = list(t)
    return sum(t)*100/len(t) if t else NA


def independent(data,info,output):
    rules = 'LEURCMSG'
    cells = {r['qid']:r['cell'] for r in info}
    assert len(cells)==len(data)
    bal,chosen = {},{}
    by_scope = {}
    for mode in ('main','noloop','tight'):
        values = {}
        for q,(d,w) in data.items():
            nums = {k:r['n'] for k,r in d[mode].items()}
            assert set(nums)=={'10','01','00','11'}
            size = sum(nums.values())
            if not size:
                continue
            values[q] = {}
            for k in rules:
                prob = {}
                for kind,r in d[mode].items():
                    a,b = r[k+'2'],r[k+'T']
                    assert a>=0 and b>=0 and a+b<=r['n']
                    prob[kind] = a+F(b,2)
                if nums['10'] and nums['01']:
                    early = 1-prob['10']/nums['10']
                    late = prob['01']/nums['01']
                    bal[mode,q,k] = early,late
                share = sum(prob.values())/size
                v = (nums['11']+nums['10']-prob['10']+prob['01'])/size
                quota = (nums['11']+nums['10']*(1-share)+nums['01']*share)/size
                values[q][k] = dict(V=v,late=share,switch=1-share,fix=(nums['10']-prob['10'])/size,
                  harm=(nums['01']-prob['01'])/size,quota=quota,ordering=v-quota)
        for row in output['natural']:
            if row['mode']!=mode:
                continue
            k = row['rule']
            for key in ['V','late','switch','fix','harm']+(['quota','ordering'] if k in 'RCM' else []):
                assert row[key]==mean(x[k][key] for x in values.values())
        chosen[mode] = {q for q in data if (mode,q,'R') in bal}
        by_scope[mode] = mode,chosen[mode]
        if mode!='main':
            by_scope['original_'+mode] = 'main',chosen[mode]
    q0 = chosen['main']
    for c in ['E1L1','E1L2','E2L1','E2L2']:
        part = {q for q in q0 if cells[q]==c}
        by_scope[c] = 'main',part
        by_scope['omit_'+c] = 'main',q0-part
    by_scope['common_within'] = 'main',{q for q in q0 if all(v['discord'] for v in data[q][1])}
    seen = {}
    for row in output['balance']:
        tag,k = row['scope'],row['rule']
        mode,subset = by_scope[tag]
        assert row['n']==len(subset)
        a,b = [mean(bal[mode,q,k][i] for q in subset) for i in [0,1]]
        v = mean(sum(bal[mode,q,k])/2 for q in subset)
        assert (a,b,v)==(row['early_correct'],row['late_correct'],row['B'])
        seen[tag,k] = v
    gain = {}
    for row in output['summary']:
        scope = row['scope']
        if not row['n']:
            assert row['G']==NA
            continue
        best = max(seen[scope,k] for k in rules if k!='C')
        gain[scope] = seen[scope,'C']-best
        assert row['G']==gain[scope] and set(row['control'])=={k for k in rules if k!='C' and seen[scope,k]==best}
    size = min(len(by_scope[c][1]) for c in ['E1L1','E1L2','E2L1','E2L2'])
    if len(q0)<256 or size<32:
        gate = 'support'
    elif seen['main','C']<55 or gain['main']<3 or any(gain[k]<=0 for k in gain if k.startswith('omit_')):
        gate = 'stop'
    else:
        gate = 'signal'
    assert output['decision'][0]['verdict']==gate
    return gate


def rebuild(root):
    if not __debug__:
        raise RuntimeError('assertions required')
    manifest = json.loads((root/'manifest.json').read_bytes())
    for name,d in manifest.items():
        b = (root/name).read_bytes()
        assert hashlib.sha256(b).hexdigest()==d['sha256'] and len(b)==d['bytes'] and len(b.splitlines())==1+d['rows']
    info = list(read(root,'questions.csv'))
    data = {r['qid']:({k:{} for k in main.MODES},[]) for r in info}
    assert len(data)==len(info)==4978
    for name in sorted(manifest):
        if name.startswith('cross_'):
            for r in read(root,name):
                t = data[r['qid']][0][r['mode']]
                assert r['cat'] not in t
                t[r['cat']] = r
        if name.startswith('within_'):
            for r in read(root,name):
                data[r['qid']][1].append(r)
    assert all([t['side'] for t in w]==['E','L'] for d,w in data.values())
    out = main.compute(data,info)
    gate = independent(data,info,out)
    for k,v in out.items():
        assert (root/(k+'.csv')).read_bytes()==main.csv_bytes(v),k
    print('Exact reconstruction',len(out),'tables',len(data),'questions',gate)


if __name__=='__main__':
    rebuild(Path('reports/020'))
