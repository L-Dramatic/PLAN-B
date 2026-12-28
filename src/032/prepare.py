"""Group integrity, template equality, anonymous permutation and independent reconstruction."""
from common import *
from views import normalize,tokenizer,wrap,render,Boundary,independent
from project import ANS,CONTEXT
from collections import Counter
import random

def pairkey(z):
    return tuple(sorted(normalize(z[k]) for k in ANS))

def slots(group,j):
    own=group[j]
    return [(group[h][c],own['prompt'],own[a]) for h in (j,1-j) for c in CONTEXT for a in ANS]

def screen(group,seen,encode):
    pairs=[]
    for row in group:
        if any(type(row[k])!=str or not normalize(row[k]) for k in ['prompt',*ANS,*CONTEXT]):
            return 'empty',None
        keys=pairkey(row)
        if keys[0]==keys[1]:
            return 'same_answer',None
        for a,b in zip(CONTEXT[::2],CONTEXT[1::2]):
            if normalize(row[a])==normalize(row[b]):
                return 'within_context',None
        pairs.append(keys)
    x,y=group
    if normalize(x['prompt'])==normalize(y['prompt']):
        return 'same_prompt',None
    if any(normalize(x[c])==normalize(y[c]) for c in CONTEXT):
        return 'cross_context',None
    if pairs[0]==pairs[1] or any(pair in seen for pair in pairs):
        return 'repeated_pair',None
    views=[]
    for j in range(2):
        ids=[]
        for c,p,a in slots(group,j):
            try:
                seq=encode(wrap(c,p),a)
            except Boundary:
                return 'boundary',None
            if len(seq)>1536:
                return 'length',None
            ids.append(seq)
        views.append(ids)
    seen.update(pairs)
    return 'ok',views

def anonymize(ids,rng):
    seq=list(range(16))
    rng.shuffle(seq)
    return seq,[seq.index(i) for i in range(16)],[ids[i] for i in seq]

def reconstruct(t,group,j):
    own=group[j]
    again=[]
    for num in range(16):
        giver=group[j ^ (num//8)]
        field=('criteria_x','criteria_y','scenario_x','scenario_y')[(num//2)%4]
        answer='response_b' if num%2 else 'response_a'
        again.append(independent(t,giver[field],own['prompt'],own[answer]))
    return again

def choose():
    lock()
    verify('pool')
    pool=read(P/'pool.json')
    assert len(pool)==2048
    t=tokenizer()
    rng=random.Random(SEED)
    seen=set()
    mapping=[]
    checks={}
    counts=Counter()
    leading=0
    total=0
    longest=0
    lengths=[]
    def size(x):
        return len(t.encode(x,add_special_tokens=False))
    with (P/'anonymous.jsonl').open('x') as dst:
        for offset in range(0,len(pool),2):
            group=pool[offset:offset+2]
            reason,views=screen(group,seen,lambda u,y:render(t,u,y))
            log(P/'screen.jsonl',offset=offset,status=reason)
            counts[reason]+=1
            if reason!='ok':
                continue
            group_key=sig([offset,[sig(q['prompt']) for q in group]])
            for j,row in enumerate(group):
                own=views[j]
                order,inv,anon=anonymize(own,rng)
                start=len(mapping)*16
                if start<64:
                    alt=reconstruct(t,group,j)
                    assert alt==own
                    for i,a in enumerate(alt):
                        checks[start+inv[i]]=a
                for a in anon:
                    print(json.dumps(a,separators=(',',':')),file=dst)
                    lengths.append(len(a))
                answer_lengths=[size(row[k]) for k in ANS]
                leading+=sum(row[k].startswith('\n') for k in ANS)
                ctx=[[size(group[h][k]) for k in CONTEXT] for h in [j,1-j]]
                sums=[sum(map(len,own[i:i+8])) for i in (0,8)]
                mapping.append(dict(group=group_key,key=sig([group_key,j]),pool=offset+j,start=start,
                     order=order,inverse=inv,answer=answer_lengths,context=ctx,total=sums,diff=sums[0]-sums[1],
                     field_hash={k:sig(row[k]) for k in ['prompt',*ANS,*CONTEXT]},
                     slots=[sig(r) for r in slots(group,j)],digests=[sig(a) for a in own],tokens=list(map(len,own))))
            if len(mapping)%128==0:
                print('qualified groups',len(mapping)//2,flush=True)
            if len(mapping)==1024:
                break
    info=dict(screened=sum(counts.values()),reasons=dict(counts),questions=len(mapping),
              answer_pairs=len(seen),calls=len(lengths),tokens=sum(lengths),longest=max(lengths,default=0),
              native_leading_LF_answers=leading,review_tokens=sum(map(len,checks.values())))
    print(info,flush=True)
    write(P/'selection.json',info)
    assert counts['ok']==512 and len(mapping)==len(seen)==1024 and len(lengths)==16384
    assert sum(lengths)<=25165824 and max(lengths)<=1536 and len(checks)==64 and info['review_tokens']<=98304
    write(P/'mapping.json',mapping)
    write(P/'review.json',checks)
    seal('anonymous',['anonymous.jsonl','review.json'])
    seal('sample',['anonymous.lock','mapping.json','selection.json','screen.jsonl','pool.lock'])

def check_maps(t,group,j,m):
    own=group[j]
    assert m['field_hash']=={k:sig(own[k]) for k in ['prompt',*ANS,*CONTEXT]}
    for h in range(16):
        context=group[j^(h>>3)][('criteria_x','criteria_y','scenario_x','scenario_y')[(h//2)%4]]
        ans=own['response_b' if h%2 else 'response_a']
        assert m['slots'][h]==sig([context,own['prompt'],ans])
    if m['start']<64:
        assert [sig(row) for row in reconstruct(t,group,j)]==m['digests']

def verify_mapping():
    lock()
    for key in ('sample','pool','anonymous','forward'):
        verify(key)
    maps=read(P/'mapping.json')
    pool=read(P/'pool.json')
    t=tokenizer()
    rng=random.Random(SEED)
    assert len(set(m['key'] for m in maps))==1024
    assert len(set(m['group'] for m in maps))==512
    assert len(set(pairkey(pool[m['pool']]) for m in maps))==1024
    assert len(set(normalize(pool[m['pool']]['prompt']) for m in maps))==1024
    admitted=[json.loads(line)['offset'] for line in (P/'screen.jsonl').read_bytes().splitlines()
              if json.loads(line)['status']=='ok']
    logit_rows=[]
    with (P/'anonymous.jsonl').open() as an,(P/'scores.jsonl').open() as sc:
        for number,m in enumerate(maps):
            j=number%2
            base=admitted[number//2]
            assert base%2==0 and m['pool']==base+j and m['start']==16*number
            partner=maps[number^1]
            assert partner['group']==m['group'] and m['context'][0]==partner['context'][1]
            check_maps(t,pool[base:base+2],j,m)
            perm=list(range(16))
            rng.shuffle(perm)
            assert perm==m['order']
            for i,k in enumerate(perm):
                assert m['inverse'][k]==i
                seq=json.loads(next(an))
                val=json.loads(next(sc))
                assert m['digests'][k]==sig(seq)==val['input_hash']
                assert val['tokens']==len(seq)==m['tokens'][k]==val['last']+1
                assert seq[-1]!=151654 and seq[-2]==151645 and val['status']=='ok'
                logit_rows.append(val)
        assert not an.read() and not sc.read()
    review=[json.loads(x) for x in (P/'recheck.jsonl').read_bytes().splitlines()]
    assert [a['idx'] for a in review]==list(reversed(range(64)))
    for a in review:
        assert all(a[k]==logit_rows[a['idx']][k] for k in ['logit','last','input_hash','tokens'])
    assert len(logit_rows)==16384
    write(P/'verified.json',dict(at=now(),mapping=True,reverse=64,coverage=len(logit_rows)))
    seal('verified',['sample.lock','forward.lock','verified.json'])

if __name__=='__main__':
    meter(sys.argv[1],{'choose':choose,'verify':verify_mapping}[sys.argv[1]])
