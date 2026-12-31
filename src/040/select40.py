"""Screen from structure only. Keep fold and position out of the scoring feed."""
from views import *
from build import COLS
from forward import BUCKETS
def rank(q):
    b=q['key'].encode()
    return hashlib.sha256(b'plan-b-040-v1|'+b).digest(),b
def material(row,m):
    c={'K':'criteria','S':'scenario'}[m]
    return row[c+'_x'],row[c+'_y'],row['prompt']
def screen(t,row):
    if conflict(row.values()):
        raise Exclude('marker')
    if any(not normalize(v) for v in row.values()):
        raise Exclude('empty')
    if any(tok in v for tok in t.all_special_tokens for v in row.values()):
        raise Exclude('special')
    result=[]
    for m in 'SK':
        batch=[quartet(t,*material(row,m),row[k]) for k in COLS[1:3]]
        result.extend([seq for pair in zip(*batch) for seq in pair])
    return result

def run():
    verify('build',['projected.json'])
    check_model()
    t=tokenizer()
    questions,data=read(P/'projected.json')
    pool=[]
    samples=[]
    flat=[]
    tables=[]
    checks=[]
    for f in range(4):
        indices=sorted((i for i,q in enumerate(questions) if q['fold']==f),key=lambda i:rank(questions[i]))
        assert len(indices)==256
        reasons=Counter()
        n=0
        for j,i in enumerate(indices):
            q=questions[i]
            state=dict(key=q['key'],fold=f,rank=j,canonical=i)
            try:
                batch=screen(t,data[i])
                assert len(batch)==16
                state.update(status='eligible',selected=n<128,lengths=list(map(len,batch)))
                if n<128:
                    samples.append(state)
                    flat.extend(batch)
                    n+=1
            except (Boundary,Exclude) as e:
                state.update(status=str(e) or 'boundary',selected=False)
            pool.append(state)
            reasons[state['status']]+=1
        write(P/f'screen{f}.json',pool[-256:])
        print(f,n,reasons,flush=True)
        assert n==128
        tables.append(dict(fold=f,n=256,selected=n,**{k:reasons[k] for k in
            'eligible marker special empty boundary identical length token_multiset body_offsets role_offsets'.split()}))
        for m in 'SK':
            start=8*int(m=='K')
            counts=[z for q in samples[-128:] for z in q['lengths'][start:start+8]]
            checks.append(dict(fold=f,material=m,n=n,views=len(counts),word_sets=n*2,word_multisets=n*2,
                token_multisets=n*2,dice=n*2,role_swaps=n*4,max_tokens=max(counts),tokens=sum(counts)))
    csvout(P/'selection.csv',tables)
    csvout(P/'invariance.csv',checks)
    assert len(flat)==8192
    order=list(range(8192))
    random.Random(SEED).shuffle(order)
    inv=[None]*8192
    with (P/'main.ids').open('x') as out:
        for j,i in enumerate(order):
            inv[i]=j
            print(json.dumps(flat[i],separators=(',',':')),file=out)
    check_route(order,inv,8192)
    write(P/'route.json',dict(order=order,inverse=inv,samples=samples,hashes=list(map(sig,flat))))
    review=[]
    for i in order[:32]:
        row=data[samples[i//16]['canonical']]
        seq=again(t,*material(row,'SK'[i//8%2]),*VIEWS[i//2%4],row[COLS[1+i%2]])
        assert seq==flat[i]
        review.append(seq)
    write(P/'main.review',review)
    pre=read(P/'preflight.json')
    counts=Counter(next(b for b in BUCKETS if len(s)<=b) for s in flat+review)
    tokens=sum(map(len,flat))
    extra=sum(map(len,review))
    need=sum(n*pre['max_s'][str(b)] for b,n in counts.items())*1.25+2640
    assert tokens<=12582912 and extra<=49152
    forecast=dict(buckets=counts,need=need,remaining=14400-elapsed(),tokens=tokens,extra=extra)
    write(P/'forecast.json',forecast)
    print(forecast,flush=True)
    assert need<=forecast['remaining']
    seal('select40',['main.ids','main.review','forecast.json','route.json','selection.csv','invariance.csv',
         *[f'screen{f}.json' for f in range(4)]])
