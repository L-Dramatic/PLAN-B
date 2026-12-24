"""Normalize question keys privately. Never project labels or reference solutions."""
import hmac,secrets
from itertools import combinations
import numpy as np
from store import *


def normalize(obj):
    return ' '.join(obj['question'].split())


def project(c):
    data = read(P/(c+'.raw'))
    assert type(data)==list and len(data)==30
    rows = {}
    for obj in data:
        q = normalize(obj)
        assert q and q not in rows
        x,d = obj['final_answers_trace'],obj['final_answers_len']
        assert type(x)==type(d)==list and len(x)==len(d)==128
        assert all(type(v)==int and v>=0 for v in d)
        rows[q] = (list(map(str,x)),d)
    return rows


def pair(cfg):
    old = Path('.private/009/processed.json')
    assert sha(old)==cfg['history']['old_raw_required']
    prior = {normalize(x) for x in read(old)}
    assert len(prior)==200 and '' not in prior
    info = read(P/'download.json')
    errors,sets,files = {},{},[]
    for c in CELLS:
        if 'error' in info['files'][c]:
            errors[c] = info['files'][c]['error']
            continue
        try:
            sets[c] = project(c)
        except (KeyError,AssertionError,ValueError,TypeError,AttributeError) as e:
            errors[c] = [type(e).__name__,e.__traceback__.tb_next.tb_lineno]
    groups = {c:set(rows) for c,rows in sets.items()}
    groups['009'] = prior
    overlaps = {a+'_'+b:len(groups[a]&groups[b]) for a,b in combinations(groups,2)}
    for letter in 'HA':
        groups[letter] = set().union(*(set(z) for c,z in sets.items() if c[0]==letter))
    overlaps['H_A'] = len(groups['H']&groups['A'])
    questions = groups['H']|groups['A']
    key = secrets.token_bytes(32)
    qids = {s:hmac.digest(key,s.encode(),'sha256').hex()[:16] for s in questions}
    assert len(set(qids.values()))==len(questions)
    save(P/'secret.json',[key.hex(),qids])
    stats = {}
    for c,rows in sets.items():
        items = []
        specials = dict(empty=0,No=0,ERR=0,zero=0)
        for s,(x,d) in rows.items():
            categories = {}
            labels = [categories.setdefault(v,len(categories)) for v in x]
            items.append(dict(qid=qids[s],old=int(s in prior),votes=labels,d=d,answers=x))
            for val,name in [('','empty'),('No','No'),('ERR','ERR')]:
                specials[name] += x.count(val)
            specials['zero'] += d.count(0)
        stream = bytearray()
        for seed in range(100):
            rng = np.random.RandomState(seed)
            for _ in items:
                perm = bytes(rng.permutation(128).astype('uint8'))
                assert sorted(perm)==list(range(128))
                stream.extend(perm)
        f = P/(c+'.pool')
        b = P/(c+'.bin')
        save(f,items)
        with b.open('xb') as fd:
            fd.write(stream)
        files.extend([f,b])
        stats[c] = dict(questions=len(items),slots=len(items)*128,special=specials,
                        permutation_sha256=sha(b),bytes=len(stream),overlap=sum(v['old'] for v in items))
    save(P/'paired.json',dict(cells=stats,overlaps=overlaps,errors=errors,prior_count=len(prior)))
    seal('paired',files+[P/'paired.json',P/'secret.json'])
    print('paired',list(stats),'errors',errors,'overlaps',overlaps)
    check('H4' in stats,'ineligible primary')


if __name__=='__main__':
    pair(guard('download'))
