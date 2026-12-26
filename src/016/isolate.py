"""Dedicated post-blind projection. No event program imports gold or raw data."""
from lock16 import *


def normalize(x):
    return ' '.join(x['question'].split())


def project(stage):
    cfg = guard(stage+'_checked')
    assert read(P/(stage+'_blind.json'))['eligible']
    history(stage,cfg)
    if stage=='D':
        cells = ['D']
        old = read(D/'gold.json')
        seen = set()
    else:
        cells = ['H4','A4']
        seen = set(read(P/'D_prompts.json'))
        assert len(seen)==200
    files = []
    for cell in cells:
        raw = read(D/'processed.json' if stage=='D' else V/(cell+'.raw'))
        mapped = read(P/(cell+'.features'))
        names = [normalize(row) for row in raw]
        assert len(set(names))==len(raw)==len(mapped) and not seen.intersection(names) and '' not in names
        seen.update(names)
        if cell=='D':
            ids = [hashlib.sha256(('PLAN-B-009/fold/v1|'+s).encode()).digest() for s in names]
        labels,projection = {},[]
        for i,(obj,(qid,fold,x,d)) in enumerate(zip(raw,mapped,strict=True)):
            if cell=='D':
                assert sorted(ids).index(ids[i])%5==fold
            a,b = obj['final_answers_trace'],obj['final_answers_len']
            assert type(a)==type(b)==list and len(a)==len(b)==128
            assert all(type(z)==int and z>=0 for z in b)
            assert list(map(str,a))==x and b==d
            assert obj['gold_answer'] is not None and not isinstance(obj['gold_answer'],(dict,list))
            g = str(obj['gold_answer'])
            labels[qid] = str(old[qid]) if cell=='D' else g
            assert labels[qid]==g
            projection.append([qid,a,b,obj['gold_answer']])
        f,g = P/(cell+'.gold'),P/(cell+'.projection')
        save(f,labels)
        save(g,projection)
        files.extend([f,g])
    file = P/(stage+'_prompts.json')
    save(file,sorted(seen))
    seal(stage+'_isolated',files+[file],stage+'_checked')


if __name__=='__main__':
    project(sys.argv[1])
