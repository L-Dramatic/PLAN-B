"""Start from the fixed JSON and shuffle again, with no primary vote or decision imports."""
from store import *
from alternate import *
import numpy as np


def regenerate():
    data = read(RAW)
    ids = read(P/'map.json')
    assert len(set(ids))==len(ids)==len(data)==200
    hashes = [hashlib.sha256(('PLAN-B-009/fold/v1|'+' '.join(x['question'].split())).encode('utf8')).hexdigest()
              for x in data]
    assert len(set(hashes))==200
    folds = [sorted(hashes).index(h)%5 for h in hashes]
    counts = Counter()
    source = []
    for obj in data:
        ans = list(map(str,obj['final_answers_trace']))
        gold = str(obj['gold_answer'])
        lens = obj['final_answers_len']
        check(len(ans)==len(lens)==128 and all(type(x)==int and x>=0 for x in lens),'raw')
        counts['absent'] += gold not in ans
        counts['duplicate_slots'] += sum(n-1 for n in Counter(ans).values())
        source.append((ans,lens,gold if gold in ans else None))
    rows = []
    with (P/'permutations.bin').open('rb') as f:
        for seed in range(100):
            rnd = np.random.RandomState(seed)
            for j,(answers,lens,g) in enumerate(source):
                arr = rnd.permutation(128).tolist()
                check(len(set(arr))==128 and f.read(128)==bytes(arr),'shuffle',seed,j)
                pair = []
                for start in [0,32]:
                    keys = arr[start:start+32]
                    pair.append(evaluate([answers[i] for i in keys],[lens[i] for i in keys]))
                for i in range(2):
                    base,h = pair[i]
                    r = dict(qid=ids[j],seed=seed,fold=folds[j],side='AB'[i],h=h,predictions=base)
                    for k,(x,n,c) in base.items():
                        r['y'+k],r['t'+k],r['n'+k] = int(x==g),c,n
                    for label,target in [('S',base['32'][0]),('D',pair[1-i][0]['32'][0]),('g',g)]:
                        marks = [int(base[k][0]==target) for k in ('8','32')]
                        if label!='g':
                            r[label+'8'],r[label+'32'] = marks
                        diff = marks[1]-marks[0]
                        r['d'+label] = diff
                        r[label+'reward8'],r[label+'reward32'] = [(-1,1)[v] for v in marks]
                        r[label+'net'] = str(Q(100*diff-9,50))
                    r['kind'] = ('fix' if r['dg']==1 else 'harm' if r['dg']==-1 else 'wrong_switch'
                                 if r['dS'] else 'same_right' if r['y8'] else 'same_wrong')
                    rows.append(r)
        check(not f.read(1),'trailing')
    inventory = read(P/'inventory.json')
    check(all(inventory[k]==v for k,v in counts.items()),'inventory')
    return sorted(rows,key=lambda r:tuple(r[k] for k in ['fold','seed','side','qid']))


def check_actions(rows):
    pilot = read(P/'pilot.json')
    plans = read(P/'tables.json')
    qs = sorted({r['qid'] for r in rows})
    folds = {r['qid']:r['fold'] for r in rows}
    pools = prep(rows)
    verified = {}
    for q in ['all']+qs:
        verified[q] = []
        for f,ref in enumerate(plans[q]):
            assert len(ref)==22
            t = fitted(pools,f,q if q!='all' and folds[q]!=f else None,sorted(ref))
            check(json.loads(json.dumps(t,default=str))==ref,'table',q,f)
            verified[q].append(t)
    for j in range(0,len(rows),40):
        batch = rows[j:j+40]
        t = verified['all'][batch[0]['fold']]
        for r,p in zip(batch,pilot[j:j+40],strict=True):
            check(key(p)==key(r) and p['h']==r['h'] and all(str(p[k])==str(v) for k,v in t[r['h']].items()),'lookup')
            r['pR'] = Q(1,4)
            check(p['pR']=='1/4','random')
        for k in 'SDME':
            order = priority(t,k)
            ranks = [order[r['h']] for r in batch]
            weights,edge,n,take = direct(ranks)
            check(sum(weights)==10,'count')
            for i,(r,w) in enumerate(zip(batch,weights)):
                p = pilot[j+i]
                check((Q(p['p'+k]),p['edge'+k],p['tie'+k],Q(p['take'+k]))==(w,int(ranks[i]==edge),n,take),
                      'allocation',j,i,k)
                r['p'+k] = w
    loo = {}
    with (P/'deletions.bin').open('rb') as f:
        for q,raw,delta in omitted(rows,verified,qs):
            check(len(raw)==159200 and f.read(len(raw))==raw,'deletion actions',q)
            loo[q] = delta
        check(not f.read(1),'loo length')
    return loo


def aggregate(rows,loo):
    totals = defaultdict(Counter)
    for r in rows:
        fields = {}
        for k in ('8','14','32','ASC','ESC'):
            for z in 'ynt':
                fields[z+k] = r[z+k]*UNIT
        for k in 'SDMER':
            p = units(r['p'+k])
            for z in 'ynt':
                fields[z+k] = p*r[z+'32']+(UNIT-p)*r[z+'8']
        for group in ('all',r['qid'],'side'+r['side'],'fold'+str(r['fold']),'block'+str(r['seed']//25),
                      'batch'+str(r['fold'])+'_'+str(r['seed'])+r['side']):
            totals[group].update(fields)
    for k,x in totals.items():
        if k.startswith('batch'):
            check(all(x['n'+p]==560*UNIT for p in ('S','D','M','E','R','14')),'batch count')
    a = totals['all']
    delta = Q(a['yD']-a['yS'],400*UNIT)
    positive = lambda prefix:sum(x['yD']>x['yS'] for k,x in totals.items() if k.startswith(prefix))
    tests = dict(threshold=delta>=Q(1,2),folds=positive('fold')>=4,sides=positive('side')==2,
                 deletions=min(loo.values())>0,price=100*a['tD']<=102*a['tS'])
    for k in ['M','E','R','14']:
        tests['beats_'+k] = a['yD']>a['y'+k]
    return dict(totals={k:{name:Q(v,UNIT) for name,v in x.items()} for k,x in totals.items()},
                loo=loo,tests=tests,passed=all(tests.values()),delta=delta)


if __name__=='__main__':
    guard('tests','input','states','training','actions','result')
    rows = regenerate()
    for k in ('states','outcome'):
        for i,(x,r) in enumerate(zip(read(P/(k+'.json')),rows,strict=True)):
            check(all(r[key]==v for key,v in x.items()),'independent '+k,i)
    print('Raw through scores matched',now())
    loo = check_actions(rows)
    ref = aggregate(rows,loo)
    save(P/'independent.json',ref)
    seal('independent',[P/'independent.json',P/'result.lock.json'])
    print('Actions, deletions and totals',now())
