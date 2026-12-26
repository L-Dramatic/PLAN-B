"""First label access, only after the blind seal. Reconcile with original SC32."""
from store import *
from matching import probability
from unordered import reference
from collections import Counter
import gzip


def attach(row,a,g):
    y,Y,original = [int(a[name]==g) for name in ('a4','a32','original')]
    d = Y-y
    assert d in (-1,0,1)
    r = dict(**row,y4=y,y32=Y,y0=original,d=d,fix=int(d==1),harm=int(d==-1),
             wrong_switch=int(not y and not Y and not row['same']),absent=int(g not in a['labels']))
    details = []
    for key,col in [('h','p0'),('h0','original_p0')]:
        p,ordered = probability(a['labels'],g,row[key])
        v,unordered = reference(a['labels'],g,row[key])
        assert 0<=p==v<=1 and (not r['absent'] or not p)
        r[col+'_num'],r[col+'_den'] = p.numerator,p.denominator
        details.append([ordered,unordered])
        if key=='h':
            assert d==(Y-p)+(p-y)
    assert d==r['fix']-r['harm'] and r['same']+r['fix']+r['harm']+r['wrong_switch']==1
    return dict(**r,matched=1),details


if __name__=='__main__':
    guard('blind')
    opened = now()
    raw = read(OLD/'processed.json')
    gold = read(OLD/'gold.json')
    items,stream = inputs()
    prompts = [' '.join(t['question'].split()) for t in raw]
    fingerprints = [hashlib.sha256(('PLAN-B-009/fold/v1|'+s).encode()).digest() for s in prompts]
    assert len(set(fingerprints))==len(raw)==200
    bykey = {}
    for j,(a,obj) in enumerate(zip(raw,items,strict=True)):
        assert obj['answers']==list(map(str,a['final_answers_trace'])) and obj['fees']==a['final_answers_len']
        assert obj['fold']==sorted(fingerprints).index(fingerprints[j])%5
        assert str(a['gold_answer'])==str(gold[obj['qid']])
        bykey[obj['qid']] = j
    summary = Counter()
    files = []
    (P/'repeat').mkdir()
    for f,b,name in chunks():
        budget()
        rows = []
        path = P/'repeat'/(name+'.csv')
        proof = P/(name+'.score.gz')
        historical = records(PUB/'repeat'/(name+'.csv'))
        with gzip.open(P/(name+'.events.gz')) as log,gzip.open(proof,'xt',compresslevel=2) as out:
            for line,x in zip(log,historical,strict=True):
                row,idx,a,independent = json.loads(line)
                try:
                    assert all(str(row[k])==x[k] for k in KEY)
                    assert hashlib.sha256(json.dumps(a,sort_keys=True).encode()).hexdigest()==independent
                    j = bykey[row['qid']]
                    offset = 128*(200*row['seed']+j)+32*(row['side']=='B')
                    assert bytes(idx)==stream[offset:offset+32]
                    obj = raw[j]
                    assert [str(obj['final_answers_trace'][i]) for i in idx]==a['labels']
                    assert [obj['final_answers_len'][i] for i in idx]==a['fees']
                    g = str(gold[row['qid']])
                    r,detail = attach(row,a,g if g in a['labels'] else None)
                    assert r['y32']==int(x['y32']) and r['C32']==int(x['t32'])
                    assert (r['h0']=='0000')==(int(x['nASC'])==4)
                    summary.update(rows=1,correct=r['y32'],tokens=r['C32'],unanimous=int(r['h0']=='0000'),
                                   references=2,early=r['y4'],paid=r['C4'],increment=r['c'])
                    rows.append(r)
                    out.write(json.dumps([hashlib.sha256(line).hexdigest(),detail,r],separators=(',',':'))+'\n')
                except Exception:
                    check(False,'first score discrepancy',row)
        assert len(rows)==2000
        write(path,rows)
        files.extend([path,proof])
        if b==3:
            print('Scored fold',f,now(),flush=True)
    assert [summary[k] for k in ('rows','correct','tokens','unanimous','references')]==[40000,30815,8689169360,23143,80000]
    assert summary['paid']+summary['increment']==summary['tokens']
    save(P/'score.json',dict(opened=opened,counts=summary))
    seal('score',files+[P/'score.json'])
