"""Dedicated raw-data boundary. Executable only after the blind lock."""
from ledger import *
import math


def isolate():
    cfg = guard('blind')
    assert history()==cfg['history']
    features = load('features.bin')
    ids = read(OLD/'secret.json')[1]
    inputs,labels = {},{}
    for c in CELLS:
        raw = read(OLD/(c+'.raw'))
        assert type(raw)==list and len(raw)==30
        group = {}
        for item in raw:
            prompt = ' '.join(item['question'].split())
            assert prompt not in group and prompt in ids
            q = ids[prompt]
            a,d = item['final_answers_trace'],item['final_answers_len']
            assert type(a)==type(d)==list and len(a)==len(d)==128
            assert all(type(x)==int and x>=0 for x in d)
            assert list(zip(map(str,a),d,strict=True))==features[c[0]][q][int(c[1]=='1')]
            g = item['gold_answer']
            assert type(g) in (str,int,float) and (type(g)!=float or math.isfinite(g))
            group[prompt] = (a,d,g)
        inputs[c] = group
    assert not inputs['A1'].keys()&inputs['H4'].keys()
    proof = {}
    errors = []
    for group in 'HA':
        a,b = inputs[group+'4'],inputs[group+'1']
        assert a.keys()==b.keys() and len(a)==30
        for prompt in a:
            q = ids[prompt]
            x,y = a[prompt],b[prompt]
            if str(x[-1])!=str(y[-1]):
                errors.append(q)
            labels[q] = str(x[-1])
            proof[q] = ((x[:2],y[:2]),y[-1])
    save(P/'identity.json',dict(question_pairs=len(proof),overlap=0,gold_mismatches=len(errors),
         special_gold={str(i):sum(g==s for g in labels.values()) for i,s in enumerate(('No','ERR',''))}))
    if errors:
        save(P/'mismatch.json',errors)
        raise ValueError('gold conflict')
    assert len(labels)==60
    save(P/'labels.json',labels)
    dump(P/'original.bin',proof)
    seal('isolate',[P/k for k in ('labels.json','original.bin','identity.json')],'blind')


if __name__=='__main__':
    isolate()
