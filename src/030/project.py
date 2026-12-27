"""Field projection by JSON byte ranges. No label, graph or checklist decoding here."""
import re
from collections import Counter
from common import *
from views import normalize,prompts,render,review_tokens,tokenizer,Boundary,valid_length
import random
TOK=re.compile(rb'"(?:[^"\\]++|\\.)*"|[][{},:]')

def parts(b):
    b=b.strip()
    assert b[:1] in (b'[',b'{') and b[-1:]==(b']' if b[0]==91 else b'}')
    depth=0
    pos=1
    for m in TOK.finditer(b,1,len(b)-1):
        ch=m[0][0]
        if ch in (91,123):
            depth+=1
        elif ch in (93,125):
            depth-=1
        elif ch==44 and depth==0:
            yield b[pos:m.start()].strip()
            pos=m.end()
        assert depth>=0
    assert depth==0
    if b[pos:-1].strip():
        yield b[pos:-1].strip()

def fields(b):
    assert b.startswith(b'{')
    result={}
    for piece in parts(b):
        m=re.match(rb'("(?:[^"\\]|\\.)*")\s*:',piece)
        assert m
        k=json.loads(m[1])
        assert k not in result
        result[k]=piece[m.end():].strip()
    return result

def source():
    b=(P/BENCH).read_bytes().strip()
    if b.startswith(b'{'):
        d=fields(b)
        if 'data' in d:
            b=d['data']
        else:
            return list(d.values())
    assert b.startswith(b'[')
    return list(parts(b))

def key(v):
    assert type(v) in (int,str) and str(v).strip()
    return json.dumps(v,ensure_ascii=False,separators=(',',':'))

def user(msgs):
    if isinstance(msgs,str):
        return msgs if normalize(msgs) else None
    if isinstance(msgs,dict):
        msgs=[msgs]
    out=[]
    for m in msgs:
        role=m['role']
        value=m['content']
        if role=='system' and (value is None or not value.strip()):
            continue
        if role!='user' or not isinstance(value,str) or not normalize(value):
            return None
        out.append(value)
    return out[0] if len(out)==1 else None

def header(z):
    ident=next(k for k in ('instruction_id','id','prompt_id','question_id') if k in z)
    query=next(k for k in ('messages','instruction','prompt','conversations','conversation') if k in z)
    return key(json.loads(z[ident])),user(json.loads(z[query]))

def group(records):
    groups={}
    counts=Counter()
    invalid=0
    for idx,b in enumerate(records):
        z=fields(b)
        kind=json.loads(z['instruction_type'])
        counts[kind]+=1
        if kind!='Single_Turn':
            continue
        uid,x=header(z)
        if x is None:
            invalid+=1
            continue
        norm=normalize(x)
        groups.setdefault(norm,[]).append((uid,idx))
    ranked=[]
    for norm,members in groups.items():
        members.sort(key=lambda pair:pair[0].encode())
        assert len(set(v[0] for v in members))==len(members)
        h=hashlib.sha256(('plan-b-030-v1\n'+norm).encode()).hexdigest()
        ranked.append((h,members))
    ranked.sort()
    assert len({h for h,m in ranked})==len(groups)
    return ranked,dict(types=dict(counts),invalid_structure=invalid,groups=len(groups),
                       duplicate_rows=sum(len(m)-1 for h,m in ranked),pool=min(240,len(groups)))

def answer_fields(raw):
    data=fields(raw)
    return key(json.loads(data['response_id'])),json.loads(data['response'])

def candidate(z,t):
    replies=list(parts(z['responses']))
    if not 2<=len(replies)<=8:
        return 'count',None
    try:
        pairs=[answer_fields(raw) for raw in replies]
    except (AssertionError,KeyError):
        return 'identity',None
    if len({u for u,v in pairs})!=len(pairs):
        return 'identity',None
    if any(type(v)!=str or not v.strip() for u,v in pairs):
        return 'empty',None
    uid,x=header(z)
    seqs=[]
    try:
        for rid,v in pairs:
            seqs.append([render(t,q,v) for q in prompts(x).values()])
    except Boundary:
        return 'boundary',None
    if not all(valid_length(a) for row in seqs for a in row):
        return 'length',None
    return 'ok',(pairs,seqs)

def select():
    lock()
    t=tokenizer()
    write(P/'first.json',dict(at=now()))
    records=source()
    ranked,counts=group(records)
    write(P/'groups.json',ranked)
    write(P/'group_counts.json',counts)
    print('projected',len(records),counts,flush=True)
    assert len(records)==842 and counts['types']['Single_Turn']==393
    assert sorted(counts['types'].values())==[202,247,393]
    seal('pool',['groups.json','group_counts.json'])
    rng=random.Random(SEED)
    maps=[]
    anon=[]
    reasons=Counter()
    repeats=0
    for h,members in ranked[:240]:
        uid,idx=members[0]
        state,data=candidate(fields(records[idx]),t)
        reasons[state]+=1
        log(P/'screen.jsonl',group=h,status=state)
        if state!='ok':
            continue
        replies,seqs=data
        repeats+=len(replies)-len(set(v for rid,v in replies))
        order=list(range(len(replies)))
        rng.shuffle(order)
        maps.append(dict(row=idx,uid=uid,group=h,order=order,start=len(anon),
                         ids=[rid for rid,v in replies],inverse=[order.index(i) for i in range(len(order))],
                         original_lengths=[len(t.encode(v,add_special_tokens=False)) for rid,v in replies]))
        for j in order:
            anon.extend(seqs[j])
        if len(maps)==160:
            break
    stats=dict(n=len(maps),screened=sum(reasons.values()),reasons=dict(reasons),repeated_positions=repeats,
               count=len(anon),tokens=sum(map(len,anon)),longest=max(map(len,anon),default=0))
    print(stats,flush=True)
    write(P/'selected.json',stats)
    assert len(maps)>=120 and len(anon)<=5120 and stats['tokens']<=7864320
    write(P/'mapping.json',maps)
    write(P/'anonymous.json',anon)
    write(P/'sequences.json',[(len(z),sig(z)) for z in anon])
    seal('samples',['mapping.json','anonymous.json','selected.json','sequences.json','screen.jsonl'])

def rebuild():
    lock()
    verify('samples')
    raw=source()
    t=tokenizer()
    samples=read(P/'mapping.json')
    back={}
    for group in samples[:8]:
        item=fields(raw[group['row']])
        uid,x=header(item)
        assert uid==group['uid']
        seq=list(parts(item['responses']))
        for j in [0,1]:
            pos=group['inverse'].index(j)
            ident,answer=answer_fields(seq[pos])
            assert ident==group['ids'][pos]
            for k,tokens in enumerate(review_tokens(t,x,answer)):
                back[group['start']+4*j+k]=tokens
    assert len(back)==64 and sum(map(len,back.values()))<=98304
    assert all((len(seq),sig(seq))==tuple(v) for seq,v in zip(back.values(),
               [read_seq for idx,read_seq in enumerate(read(P/'sequences.json')) if idx in back],strict=True))
    write(P/'review.json',back)
    seal('review',['review.json'])

if __name__=='__main__':
    meter(sys.argv[1],{'select':select,'rebuild':rebuild}[sys.argv[1]])
