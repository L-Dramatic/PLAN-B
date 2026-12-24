"""Private pipeline through the pre-label action seal."""
import hashlib,secrets,json
import numpy as np
from store import *
from primary import baseline,proxy,plan,schedule,deletion


def split():
    guard('tests')
    data = read(RAW)
    check(type(data)==list and len(data)==200,'rows')
    keys,ids,labels,items = [],[],{},[]
    for j,obj in enumerate(data):
        check(set(obj)>={'question','final_answers_trace','final_answers_len','gold_answer'},'fields',j)
        prompt = ' '.join(obj['question'].split())
        check(prompt and prompt not in keys,'duplicate',j)
        keys.append(prompt)
        answers,lens = obj['final_answers_trace'],obj['final_answers_len']
        check(type(answers)==type(lens)==list and len(answers)==len(lens)==128 and
              all(type(x)==int and x>=0 for x in lens),'slots',j)
        q = secrets.token_hex(8)
        ids.append(q)
        labels[q] = obj['gold_answer']
        items.append(dict(qid=q,answers=list(map(str,answers)),fees=lens))
    hashes = [hashlib.sha256(b'PLAN-B-009/fold/v1|'+s.encode()).digest() for s in keys]
    check(len(set(ids))==len(set(hashes))==200,'collision')
    for rank,j in enumerate(sorted(range(200),key=hashes.__getitem__)):
        items[j]['fold'] = rank%5
    save(P/'gold.json',labels)
    save(P/'features.json',items)
    save(P/'map.json',ids)
    seal('input',[P/'gold.json',P/'features.json',P/'map.json',P/'tests.lock.json'])


def states():
    guard('tests','input')
    items = read(P/'features.json')
    rows = []
    idxfile = P/'permutations.bin'
    with idxfile.open('xb') as fp:
        for seed in range(100):
            rng = np.random.RandomState(seed)
            for item in items:
                arr = np.arange(128)
                rng.shuffle(arr)
                idx = arr.tolist()
                check(sorted(idx)==list(range(128)) and not set(idx[:32]).intersection(idx[32:64]),'permutation')
                fp.write(bytes(idx))
                pair = []
                for j in (0,32):
                    slots = idx[j:j+32]
                    pair.append(baseline([item['answers'][k] for k in slots],[item['fees'][k] for k in slots]))
                for a,side in enumerate('AB'):
                    h,v = pair[a]
                    rows.append(dict(qid=item['qid'],fold=item['fold'],seed=seed,side=side,
                                     h=h,**proxy(v,pair[1-a][1]),predictions=v))
    rows.sort(key=lambda r:(r['fold'],r['seed'],r['side'],r['qid']))
    save(P/'states.json',rows)
    seal('states',[idxfile,P/'states.json',P/'input.lock.json'])


def fit_all():
    guard('tests','states')
    rows = read(P/'states.json')
    qs,plans = plan(rows)
    fold = {x['qid']:x['fold'] for x in rows}
    for omit,tables in plans.items():
        for f,t in enumerate(tables):
            check(sum(a['rows'] for a in t.values())==32000-200*int(omit is not None and fold[omit]!=f),'train count')
    save(P/'tables.json',{'all' if q is None else q:t for q,t in plans.items()})
    seal('training',[P/'tables.json',P/'states.lock.json'])


def lock_actions():
    guard('tests','training','states')
    from fractions import Fraction
    plans = read(P/'tables.json')
    for tables in plans.values():
        for table in tables:
            for info in table.values():
                for k in 'SD':
                    info[k] = Fraction(info[k])
    rows = read(P/'states.json')
    visible = [{**key(x),'h':x['h']} for x in rows]
    probs = schedule(visible,plans.pop('all'))
    pilot = [{**x,**y} for x,y in zip(visible,probs,strict=True)]
    save(P/'pilot.json',pilot)
    omitted = P/'deletions.bin'
    with omitted.open('xb') as f:
        for q,b in deletion(visible,sorted(plans),plans):
            f.write(b)
    seal('actions',[P/'pilot.json',omitted,P/'training.lock.json',P/'states.lock.json'])


if __name__=='__main__':
    for step in (split,states,fit_all,lock_actions):
        step()
        print(step.__name__,now(),flush=True)
