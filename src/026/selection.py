"""Pool construction, simulated author serialization and chunked tokenizer."""
import random
from typing import NamedTuple
from base import *

class Row(NamedTuple):
    step:int
    line:int
    score:float
    uid:object

def numeric(v):
    assert type(v) in (float,int) and math.isfinite(v)
    return v

def scan(source,real):
    pools,questions,inverse,groups={}, {}, {}, {}
    outs=set()
    dup=[0,0]
    for step,lines in source:
        for i,line in enumerate(lines,1):
            rec=json.loads(line)
            text=rec['input']
            key=rec.get('question_key') or text
            uid=rec['uid']
            assert type(text)==str and text and type(key)==str and key
            assert type(uid) in (str,int) and uid!='' and type(rec['output'])==str
            assert type(rec['step']) in (int,str) and int(rec['step'])==step
            assert questions.setdefault(key,text)==text and inverse.setdefault(text,key)==key
            key=inverse[text]
            assert groups.setdefault((step,uid),key)==key
            label=numeric(rec['score'])
            assert label in (1,0)
            side=int(1-label)
            teacher=next((rec[k] for k in ('behavior_logp_mean','rollout_logp_mean','logp_mean') if rec.get(k) is not None),None)
            score=numeric(teacher)
            pools.setdefault(key,[[],[]])[side].append(Row(step,i,score,uid))
            ident=(key,side,hashlib.sha256(rec['output'].encode()).digest())
            dup[side]+=int(ident in outs)
            outs.add(ident)
    mixed={q:pair for q,pair in pools.items() if all(pair)}
    pos,neg=[sum(len(v[j]) for v in pools.values()) for j in range(2)]
    facts=dict(rows=pos+neg,groups=len(groups),questions=len(pools),positive_questions=sum(bool(x[0]) for x in pools.values()),
               positive=pos,negative=neg,mixed=len(mixed),duplicate_pos=dup[0],duplicate_neg=dup[1])
    if real:
        assert list(facts.values())[:7]==[239592,14976,11916,10897,139923,99669,N]
    return mixed,questions,facts

def rank(pool):
    return sorted(pool,key=lambda r:(-r.score,r.step,r.line))

def choose(mixed,text):
    orders,ranked,top,rand={}, {}, {}, {}
    rng=random.Random(42)
    for key,pair in mixed.items():
        assert all(pair)
        ranked[key]=[rank(rows) for rows in pair]
        top[key]=tuple(rows[0] for rows in ranked[key])
        rand[key]=tuple(rng.choice(rows) for rows in pair)
    orders['R42']=list(mixed)
    rng.shuffle(orders['R42'])
    orders['T']=sorted(mixed,key=lambda q:(-len(mixed[q][0])/sum(map(len,mixed[q])),text[q]))
    random.Random(43).shuffle(orders['T'])
    return ranked,dict(T=top,R42=rand),orders

def serialize(key,pair,raw,T):
    a,b=raw
    pos,neg=pair
    obj=dict(prompt=a['input'],group_key=key,question_key=a.get('question_key',key),
             chosen=a['output'],rejected=b['output'],uid=a['uid'],num_pos_available=len(pos),num_neg_available=len(neg))
    for pref,r in zip(('chosen_','rejected_'),raw):
        for k,v in r.items():
            if k not in ('input','output'):
                obj[pref+k]=v
    if T:
        obj.update(pair_rank_within_question=1,chosen_teacher_rank=1,rejected_teacher_rank=1,
                   teacher_topk_limit=1,selection_strategy='teacher_logp_mean_aligned')
    total=len(pos)+len(neg)
    obj.update(question_num_total=total,question_num_pos=len(pos),question_num_neg=len(neg),question_pool='mixed',
               question_pass_rate_global=len(pos)/total,
               question_avg_pos_teacher_logp=sum(r.score for r in sorted(pos,key=lambda z:(z.step,z.uid)))/len(pos))
    return (json.dumps(obj,ensure_ascii=False)+'\n').encode()

def digest(mixed,choices,order,raw):
    expected={'T':(85812154,'99c06475b301e4e97710009e37ddded7519b9cc596441ca9c62a35da6a9b2469'),
              'R42':(73546985,'44d5dbc1ab758f4af254b0d7840b5905164d0305322f2a8878d69d35720790fd')}
    result={}
    for name in ('T','R42'):
        h=hashlib.sha256()
        n=0
        for q in order[name]:
            blob=serialize(q,mixed[q],[raw[r[:2]] for r in choices[name][q]],name=='T')
            n+=len(blob)
            h.update(blob)
        result[name]=dict(rows=len(order[name]),bytes=n,sha256=h.hexdigest(),exact=(n,h.hexdigest())==expected[name])
    return result

def batched(tok,records,size=48):
    for i in range(0,len(records),size):
        chunk=records[i:i+size]
        enc=tok.encode_batch([s for _,s in chunk],add_special_tokens=False)
        assert len(enc)==len(chunk)
        for (key,_),z in zip(chunk,enc):
            yield key,len(z.ids)

def encode(mixed,text,choices,order):
    tok=tokenizer()
    needed={r[:2] for arm in choices.values() for pair in arm.values() for r in pair}
    required={r[:2] for pair in mixed.values() for pool in pair for r in pool}
    prompts=dict(batched(tok,[(q,text[q]) for q in mixed]))
    assert min(prompts.values())>0 and len(prompts)==N
    raw,lengths={},{}
    for step,lines in chunks('encode'):
        work=[]
        for i,line in enumerate(lines,1):
            k=(step,i)
            if k in required:
                obj=json.loads(line)
                work.append((k,obj['output']))
                if k in needed:
                    raw[k]=obj
        lengths.update(batched(tok,work))
        if step%15==0 or step==234:
            print('encoded shards',step,'responses',len(lengths),'peak',peak(),'elapsed',round(elapsed()),flush=True)
    assert lengths.keys()==required and raw.keys()==needed
    return prompts,lengths,digest(mixed,choices,order,raw)
