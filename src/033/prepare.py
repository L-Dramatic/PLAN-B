"""Private preparation only. Flat anonymous feeds are isolated from the fit and scoring maps."""
import random,re
from collections import Counter
from common import *
from views import normalize,tokenizer,wrap,render,Boundary,independent
from project import ANS,K,S,pair

N={'old':4096,'new':8192,'guard':1161}
REVIEW={'old':16,'new':32,'guard':16}
SEEDS=dict(old=33033,new=33034,guard=33035)

def permutation(n,seed):
    order=list(range(n))
    random.Random(seed).shuffle(order)
    inv=[None]*n
    for i,j in enumerate(order):
        inv[j]=i
    assert all(order[j]==i for i,j in enumerate(inv))
    return order,inv

def project_lines(file,indices):
    with file.open('rb') as f:
        data={j:json.loads(x) for j,x in enumerate(f) if j in indices}
    assert data.keys()==set(indices)
    return data

def if_ids(indices):
    # Skip all non-A arrays mechanically without interpreting token IDs.
    b=cache('030','anonymous.json').read_bytes()
    seq=list(re.finditer(rb'\[[\s0-9,]+\]',b))
    assert len(seq)==4644
    return {k:json.loads(seq[k][0]) for k in indices}

def screen(z,exclude,used,engine):
    if not all(type(z[k])==str and normalize(z[k]) for k in ['prompt']+ANS+K+S):
        return 'empty',None
    for name,fields in [('answer',ANS),('standard',K),('scenario',S)]:
        if normalize(z[fields[0]])==normalize(z[fields[1]]):
            return name,None
    h=pair(z)
    if h in exclude or h in used:
        return 'repeat',None
    try:
        seq=[engine(wrap(z[k],z['prompt']),z[a]) for k in K+S for a in ANS]
    except Boundary:
        return 'boundary',None
    if any(len(x)>1536 for x in seq):
        return 'length',None
    used.add(h)
    return 'ok',seq

def save(name,ids,lengths,keys,rebuild,reference=None):
    assert len(ids)==N[name]==len(lengths)
    order,inv=permutation(len(ids),SEEDS[name])
    review=[rebuild(k) for k in order[:REVIEW[name]]]
    assert all(review[i]==ids[k] for i,k in enumerate(order[:REVIEW[name]]))
    assert all(0<len(x)<=1536 and x[-2]==151645 and x[-1]!=151654 for x in ids)
    with (P/(name+'.ids')).open('x') as f:
        for k in order:
            print(json.dumps(ids[k],separators=(',',':')),file=f)
    write(P/(name+'.review'),review)
    write(P/(name+'.map'),dict(keys=keys,order=order,inverse=inv,length=lengths,
          tokens=list(map(len,ids)),hashes=list(map(sig,ids)),reference=reference))
    seal(name+'_feed',[name+'.ids',name+'.review'])
    seal(name+'_map',[name+'.map',name+'_feed.lock'])

def old(t):
    mapped=read(cache('032','mapping.json'))
    raw=read(P/'old_K.json')
    selection=read(cache('032','selection.json'))
    screenlog=lines(cache('032','screen.jsonl'))
    verified=read(cache('032','verified.json'))
    accepted=[s['offset'] for s in screenlog if s['status']=='ok']
    assert verified['coverage']==selection['calls']==16384 and len(accepted)==512
    pos=[m['start']+m['inverse'][s] for m in mapped for s in range(4)]
    assert len(set(pos))==4096
    ids=project_lines(cache('032','anonymous.jsonl'),set(pos))
    refs=project_lines(cache('032','scores.jsonl'),set(pos))
    lengths=[]
    keys=[]
    for i,(r,m) in enumerate(zip(raw,mapped,strict=True)):
        assert m['start']==16*i and m['pool']==accepted[i//2]+i%2
        assert m['group']==mapped[i^1]['group']
        keys.append([m['key'],m['group']])
        for k in ['prompt']+ANS+K:
            assert sig(r[k])==m['field_hash'][k]
        for j in range(4):
            assert m['order'][m['inverse'][j]]==j
            v=pos[4*i+j]
            x=render(t,wrap(r[K[j//2]],r['prompt']),r[ANS[j%2]])
            assert x==ids[v] and sig(x)==m['digests'][j]==refs[v]['input_hash']
            lengths.append(len(t.encode(r[ANS[j%2]],add_special_tokens=False)))
            assert lengths[-1]==m['answer'][j%2]
    assert len(set(a for a,b in keys))==1024 and len(set(b for a,b in keys))==512
    def review(j):
        r=raw[j//4]
        return independent(t,r['criteria_y' if j%4>=2 else 'criteria_x'],r['prompt'],r[ANS[j%2]])
    save('old',[ids[k] for k in pos],lengths,keys,review,[refs[k]['logit'] for k in pos])

def new(t):
    blocked=read(P/'exclude.json')
    oldkeys=set(blocked['prompt'])
    exclude=set(blocked['pairs'])
    raws=read(P/'candidate.json')
    index=read(P/'candidate_index.json')
    ids=[]
    lengths=[]
    used=set()
    names=set()
    kept=[]
    reasons=Counter()
    repeats={}
    for i,z in enumerate(raws):
        key=sig(normalize(z['prompt']))
        assert key not in oldkeys and key not in names
        names.add(key)
        reason,seq=screen(z,exclude,used,lambda x,y:render(t,x,y))
        reasons[reason]+=1
        log(P/'screen.jsonl',rank=i+2049,status=reason,key=key)
        if reason!='ok':
            continue
        kept.append(dict(key=key,offset=i,index=index[i],rank=2049+i,
                    hashes={k:sig(v) for k,v in z.items()},answer_pair=pair(z)))
        ids.extend(seq)
        lengths.extend([len(t.encode(z[k],add_special_tokens=False)) for k in ANS]*4)
        if len(kept)==1024:
            break
    assert len(used)==len(kept)==1024 and used.isdisjoint(exclude) and names.isdisjoint(oldkeys)
    for label,fields in [('answer',ANS),('scenario',S)]:
        original=set(blocked[label])
        values=[sig(normalize(raws[q['offset']][k])) if label=='answer' else q['hashes'][k] for q in kept for k in fields]
        repeats[label]=dict(overlap_occurrences=sum(x in original for x in values),
                            shared_distinct=len(set(values)&original),within_extra=len(values)-len(set(values)))
    write(P/'selection.json',dict(reasons=reasons,screened=sum(reasons.values()),overlaps=repeats,
                                 prompt_overlap=0,pair_overlap=0))
    def review(j):
        r=raws[kept[j//8]['offset']]
        field=('criteria_x','criteria_y','scenario_x','scenario_y')[(j//2)%4]
        return independent(t,r[field],r['prompt'],r['response_b' if j%2 else 'response_a'])
    save('new',ids,lengths,kept,review)
    seal('screen',['new_map.lock','screen.jsonl','selection.json'])

def instruction():
    layout=read(cache('030','mapping.json'))
    assert len(layout)==read(cache('030','selected.json'))['n']==160
    pos=[]
    lengths=[]
    keys=[]
    for m in layout:
        assert m['start']==4*len(pos)
        keys.append(dict(group=m['group'],order=m['order'],inverse=m['inverse'],start=len(pos)))
        for j,k in enumerate(m['order']):
            assert m['inverse'][k]==j
            pos.append(m['start']+4*j)
            lengths.append(m['original_lengths'][k])
    assert pos==list(range(0,4644,4))
    ids=if_ids(pos)
    refs=project_lines(cache('030','scores.jsonl'),set(pos))
    checks=read(cache('030','sequences.json'))
    for i in pos:
        assert [len(ids[i]),sig(ids[i])]==checks[i] and refs[i]['tokens']==len(ids[i])
    assert sum(map(len,ids.values()))==647255
    review_pos=permutation(1161,33035)[0][:16]
    second=if_ids([4*i for i in review_pos])
    save('guard',[ids[k] for k in pos],lengths,keys,lambda i:second[4*i],[refs[k]['logit'] for k in pos])

def plan():
    lock()
    verify('projection')
    t=tokenizer()
    old(t)
    new(t)
    instruction()
    speed=read(P/'preflight.json')['max_s']
    seconds={}
    counts={}
    for name in N:
        verify(name+'_feed')
        verify(name+'_map')
        lens=read(P/(name+'.map'))['tokens']
        extra=list(map(len,read(P/(name+'.review'))))
        buckets=Counter(next(b for b in [256,768,1536] if l<=b) for l in lens+extra)
        seconds[name]=sum(speed[str(k)]*n for k,n in buckets.items())
        counts[name]=dict(n=len(lens),tokens=sum(lens),max=max(lens),extra=sum(extra),buckets=buckets)
    total=sum(x['tokens'] for x in counts.values())
    review=sum(x['extra'] for x in counts.values())
    assert total<=20657664 and review<=98304
    need=sum(seconds.values())*1.25+3240
    remaining=14400-elapsed()
    write(P/'forecast.json',dict(counts=counts,tokens=total,review=review,seconds=seconds,need=need,remaining=remaining))
    assert need<=remaining
    seal('budget',['forecast.json','screen.lock','projection.lock']+[k+'_map.lock' for k in N])
    print('feeds locked, budget check',need,remaining,flush=True)

if __name__=='__main__':
    meter('plan',plan)
