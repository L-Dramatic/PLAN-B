"""Teacher-only planning. No student input to the planner."""
from common import *
import secrets

def number(v):
    assert type(v) in (int,float) and math.isfinite(v)
    return float(v)

def cost(row):
    parts=[number(row[k]) for k in ['prompt_length','response_length']]
    assert all(v>0 and v.is_integer() for v in parts)
    return sum(map(int,parts))

def cid(r):
    return hashlib.sha256(json.dumps([r[k] for k in ('step','uid','input','output')],
        ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def key(r):
    q=r.get('question_key') or r['input']
    assert isinstance(q,str) and q and isinstance(r['input'],str) and r['input']
    return q

def split(q):
    return int.from_bytes(hashlib.sha256(('PLAN-B-022-v1|'+q).encode()).digest(),'big')

def scan(root,parts):
    pool=defaultdict(list)
    prompts,inverse,groups={},{},{}
    data=[]
    count=0
    for file in parts:
        s=int(Path(file).stem)
        for i,r in enumerate(rows(root/file)):
            count+=1
            q=key(r)
            assert int(r['step'])==s and r['uid'] not in (None,'') and isinstance(r['output'],str)
            assert prompts.setdefault(q,r['input'])==r['input'] and inverse.setdefault(r['input'],q)==q
            q=inverse[r['input']]
            assert groups.setdefault((s,r['uid']),q)==q
            assert number(r['score']) in (0,1)
            if r.get('acc') not in (None,''):
                assert r['acc']==r['score']
            val=number(next(r[k] for k in ('behavior_logp_mean','rollout_logp_mean','logp_mean') if r.get(k) not in (None,'')))
            c=cost(r)
            if r['score']==1:
                pool[q].append(len(data))
                fields={k:r[k] for k in ('score','acc','logp_mean','logp_sum','behavior_logp_mean','rollout_logp_mean','response_length','prompt_length') if k in r}
                data.append(dict(q=q,s=s,i=i,step=r['step'],uid=r['uid'],cid=cid(r),out=r['output'].encode(),t=val,c=c,fields=fields))
    for ids in pool.values():
        ids.sort(key=lambda j:(-data[j]['t'],data[j]['s'],data[j]['i']))
    return data,dict(pool),prompts,len(groups),count

def unique(data,pool):
    assert len({x['cid'] for x in data})==len(data)
    assert all(len(set(data[j]['out'] for j in ids))==len(ids) for ids in pool.values())

def official(path,win,data,prompts,scores=None):
    seen=set()
    cols=Counter()
    for r in rows(path):
        q=key(r)
        assert q not in seen and q in win and prompts[q]==r['input']
        seen.add(q)
        j=win[q]
        a=data[j]
        assert q==a['q'] and r['output'].encode()==a['out'] and r['step']==a['step'] and r['uid']==a['uid']
        assert cid(r)==a['cid']==r.get('candidate_id',a['cid'])
        assert r.get('selection_question_key',q)==q
        for k,v in a['fields'].items():
            if k in r:
                assert r[k]==v
                cols[k]+=1
        if scores is not None:
            available=[k for k in ['student_logp_mean','student_logp','student_selection_score'] if r.get(k)!=None]
            assert available
            for k in available:
                assert number(r[k])==scores[j][0]
                cols[k]+=1
    assert seen==set(win)
    return dict(matches=len(seen),fields=cols)


def digest(prefix,q):
    return int.from_bytes(hashlib.sha256((prefix+q).encode('utf8')).digest(),'big')

def batches(keys,newid):
    order=sorted((digest('PLAN-B-024-block-v1|',q),q) for q in keys)
    assert len(order)==len({x for x,q in order})
    out={}
    for i,(_,q) in enumerate(order):
        if not i%64:
            batch=newid()
        out[q]=batch
    return out

def stage_a(root,parts,newid):
    data,pool,prompts,groups,count=scan(root,parts)
    unique(data,pool)
    teacher=official(root/TEACH,{q:v[0] for q,v in pool.items()},data,prompts)
    h={q:split(q) for q in prompts}
    assert len(set(h.values()))==len(h)
    for prefix in ['PLAN-B-024-block-v1|','PLAN-B-024-control-v1|']:
        assert len({digest(prefix,q) for q in pool})==len(pool)
    items,ids,info={},{},[]
    for d in 'CV':
        keys=[q for q in pool if (h[q]%3==0)==(d=='C')]
        blocks=batches(keys,newid)
        deck=[]
        for q in keys:
            token=newid()
            assert token not in items
            ids[q]=token
            n=len(pool[q])
            t=[data[i]['t'] for i in pool[q][:4]]
            c=[data[i]['c'] for i in pool[q]]
            items[token]=dict(domain=d,batch_id=blocks[q],n=n,t=t,cost=c,band=band(n),quart=NA,
                h=h[q],hash=digest('PLAN-B-024-control-v1|',q))
            if n>=4:
                deck.append((F.from_float(t[0])-F.from_float(t[1]),h[q],token))
        for i,(_,_,name) in enumerate(sorted(deck)):
            items[name]['quart']=1+4*i//len(deck)
        total=sum((v%3==0)==(d=='C') for v in h.values())
        info.append(dict(domain=d,total=total,zero=total-len(keys),N=len(keys),positive=sum(len(pool[q]) for q in keys),
            n4=len(deck),batches=len(set(blocks.values())),tail=(len(keys)-1)%64+1 if keys else 0))
    assert len(set(items)|{z['batch_id'] for z in items.values()})==len(items)+sum(x['batches'] for x in info)
    pure={k:make_plan(items,k) for k in RULES if k not in DYN}
    return (data,pool,prompts,ids),items,pure,dict(raw=count,groups=groups,questions=len(prompts),
        solved=len(pool),positive=len(data),teacher=teacher,duplicate_ids=0,duplicate_outputs=0,flow=info)

def run():
    from independent import rescan,compare
    cfg=guard('freeze')
    ev=open_stage('A',A,cfg)
    bundle,items,pure,info=stage_a(RAW,A[:-1],lambda:secrets.token_hex(12))
    assert [info[k] for k in ('raw','groups','questions','solved','positive')]==[239592,14976,11916,10897,139923]
    assert [(r['N'],r['positive'],r['n4'],r['batches']) for r in info['flow']]==[(3670,47261,3273,58),(7227,92662,6450,113)]
    independent=rescan(RAW,A[:-1],bundle,items)
    compare(independent,pure)
    dump('teacher.bin',bundle)
    dump('view.bin',items)
    dump('alternative.bin',independent)
    dump('pure.bin',pure)
    save(P/'A.json',info)
    csvout(R/'flow.csv',info['flow'])
    lock('A',['teacher.bin','view.bin','alternative.bin','pure.bin','A.json']+end_stage('A',ev,A),'freeze')
    print(info)
