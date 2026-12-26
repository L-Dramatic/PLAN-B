"""Direct scoring and independent reconstruction from raw projected slots."""
import gzip,csv
from collections import Counter
from lock16 import *
from analysis16 import METHODS
from rebuild import prior,validate,blocks


def alt(tag,data,index,stream,a):
    j = index[tag['qid']]
    q,x,l,g = data[j]
    offset = 128*(len(data)*tag['seed']+j)+{'A':0,'B':32}[tag['side']]
    seq = stream[offset:offset+32]
    answers = [str(x[seq[i]]) for i,_,_,_ in a['obs'][:4]]
    assert answers==[z[1] for z in a['obs'][:4]]
    assert [l[seq[z[0]]] for z in a['obs']]==[z[2] for z in a['obs']]
    groups = Counter(answers)
    best = max(groups.values())
    e = next(z for z in answers if groups[z]==best)
    late = next(z for z in answers if z!=e) if best==2 and len(groups)==2 else None
    return int(str(g)==e),int(str(g)==late) if late is not None else ''


def legacy(rows):
    prev = Path('reports/015/repeat')
    i = 0
    for name in blocks('D'):
        with (prev/(name+'.csv')).open(encoding='utf8') as f:
            for x in csv.DictReader(f):
                r = rows[i]
                i += 1
                try:
                    assert all(x[k]==str(r[k]) for k in ('qid','fold','seed','side','h','u','C4','crossing','simultaneous'))
                    assert int(x['y4'])==r['yE']
                    r.update(h0=x['h0'],m0=max(Counter(x['h0']).values()),y0=int(x['y0']),
                             p0_num=int(x['p0_num']),p0_den=int(x['p0_den']),old_match=1)
                    r['lower'],r['upper'] = prior(r)
                except Exception:
                    save(P/'prior_conflict.json',[i,x,r])
                    raise
    assert i==len(rows)


def score(stage):
    guard(stage+'_isolated')
    opened = time16()
    rows = read(P/(stage+'_rows.json'))
    pool = {}
    for c in (['D'] if stage=='D' else ['H4','A4']):
        raw = read(P/(c+'.projection'))
        pool[c] = read(P/(c+'.gold')),raw,{v[0]:j for j,v in enumerate(raw)},(P/(c+'.order')).read_bytes()
    with gzip.open(P/(stage+'.events.gz'),'rt',encoding='utf8') as log:
        for r,line in zip(rows,log,strict=True):
            tag,a = json.loads(line)
            try:
                assert all(r[k]==v for k,v in tag.items())
                gold,data,index,stream = pool[r['cell']]
                target = gold[r['qid']]
                e = int(a['e']==target)
                l = int(a['l']==target) if r['tie'] else ''
                e2,l2 = alt(tag,data,index,stream,a)
                assert (e,l)==(e2,l2)
                for m in METHODS[:-2]:
                    if m=='U' and r['tie']:
                        assert e+l==e2+l2
                    else:
                        assert int(a['l' if r[m] else 'e']==target)==[e2,l2][r[m]]
                r.update(yE=e,yL=l,common='' if r['tie'] else e,scored=1)
            except Exception:
                save(P/'score_conflict.json',[tag,r,a])
                raise
    done = time16()
    if stage=='D':
        legacy(rows)
    validate(rows,stage)
    f,g = P/(stage+'_scores.json'),P/(stage+'_time.json')
    save(f,rows)
    save(g,dict(opened=opened,scored=done,legacy_end=time16() if stage=='D' else None))
    seal(stage+'_score',[f,g],stage+'_isolated')


if __name__=='__main__':
    score(sys.argv[1])
