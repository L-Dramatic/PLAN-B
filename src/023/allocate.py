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

def plan(data,pool,h,newid):
    qs={}
    pairs=[]
    flows=[]
    costs=[]
    for domain in 'CV':
        keys=[q for q in pool if (h[q]%3==0)==(domain=='C')]
        for q in keys:
            ids=pool[q]
            n=len(ids)
            cap=lambda k:min(n,k) if n>1 else 0
            pref=[0]
            for j in ids:
                pref.append(pref[-1]+data[j]['c'])
            z=dict(qid=newid(),domain=domain,n=n,band=band(n),both=int(len({data[i]['s']>117 for i in ids})==2),
                    quart=NA,pair_id=NA,role='single',E=0,P23=0,D=0,Dm=0,U=F(0),prefix=pref,
                    k=dict(R=0,K2=cap(2),K4=cap(4),K8=cap(8),Full=cap(n)))
            if n>=4:
                gap=lambda j:F.from_float(data[ids[0]]['t'])-F.from_float(data[ids[j]]['t'])
                z.update(d2=gap(1),d4=gap(3))
            qs[q]=z
        order=sorted((q for q in keys if qs[q]['n']>=4),key=lambda q:(qs[q]['d2'],h[q]))
        for i,q in enumerate(order):
            qs[q]['quart']=1+4*i//len(order)
        local=[]
        for a,b in zip(order[:len(order)//2],reversed(order)):
            x,y=qs[a],qs[b]
            pid=newid()
            inc=x['prefix'][4]-x['prefix'][2]
            drop=y['prefix'][2]
            strict=x['d2']<y['d2']
            cheap=inc<=drop
            deep=x['d4']<y['d2']
            ok=int(strict and cheap)
            row=dict(domain=domain,pair_id=pid,a=a,b=b,d2_ok=int(strict),cost_ok=int(cheap),d4_ok=int(deep),
                E=ok,D=ok,P23=ok*int(deep),Dm=0,U=F(0),inc=inc,drop=drop,gap=y['d2']-x['d2'])
            local.append(row)
        eligible=[r for r in local if r['E']]
        m=sum(r['P23'] for r in eligible)
        e=len(eligible)
        for i,r in enumerate(sorted(eligible,key=lambda r:(-r['gap'],h[r['a']],h[r['b']]))):
            r.update(Dm=int(i<m),U=F(m,e))
        for r in local:
            for side in 'ab':
                qs[r[side]].update(role=side,**{k:r[k] for k in ['pair_id','E',*SW]})
        pairs.extend(local)
        for q in keys:
            z=qs[q]
            for k in SW:
                z['k'][k]=z['k']['K2']+(2 if z['role']=='a' else -2)*z[k]
        flows.append(dict(domain=domain,N=len(keys),positive=sum(qs[q]['n'] for q in keys),
            both=sum(qs[q]['both'] for q in keys),eligible_n=len(order),paired=len(local),single=len(keys)-2*len(local),
            middle=len(order)%2,e=e,m=m,no_gap=sum(1-r['d2_ok'] for r in local),
            cost_reject=sum(r['d2_ok']*(1-r['cost_ok']) for r in local),deep_reject=e-m))
        for k in RULES:
            nr=sum(qs[q]['k'][k] for q in keys)
            tok=sum(qs[q]['prefix'][int(qs[q]['k'][k])] for q in keys) if k!='U' else (
                sum(qs[q]['prefix'][qs[q]['k']['K2']] for q in keys)+sum(r['U']*(r['inc']-r['drop']) for r in local))
            active=k in SW
            costs.append(dict(domain=domain,rule=k,rows=nr,proxy=tok,rows4=nr*4,proxy4=tok*4,
                switches=sum(r[k] for r in local) if active else 0,overlap_P=sum(r[k]*r['P23'] for r in local) if active else 0,
                added=sum(r[k]*r['inc'] for r in local) if active else 0,saved=sum(r[k]*r['drop'] for r in local) if active else 0,
                violations=sum(r[k]>0 and r['inc']>r['drop'] for r in local) if active else 0))
        by={v['rule']:v for v in costs if v['domain']==domain}
        for k,v in by.items():
            for col in ['rows','proxy']:
                for ref in ['K2','Full']:
                    v[col+'_'+ref]=F(v[col],by[ref][col]) if by[ref][col] else NA
                v[col+'_delta']=v[col]-by['K2'][col]
            if k in SW:
                assert v['rows_delta']==v['violations']==0 and v['proxy_delta']==v['added']-v['saved']<=0
    assert len({z['qid'] for z in qs.values()}|{p['pair_id'] for p in pairs})==len(qs)+len(pairs)
    return qs,pairs,flows,costs

def stage_a(root,parts,newid):
    data,pool,prompts,groups,count=scan(root,parts)
    unique(data,pool)
    teacher=official(root/TEACH,{q:v[0] for q,v in pool.items()},data,prompts)
    h={q:split(q) for q in prompts}
    assert len(set(h.values()))==len(h)
    qs,pairs,flows,costs=plan(data,pool,h,newid)
    for r in flows:
        r['total']=sum((h[q]%3==0)==(r['domain']=='C') for q in prompts)
        r['zero']=r['total']-r['N']
    return (data,pool,prompts,h,qs,pairs),flows,costs,dict(raw=count,groups=groups,questions=len(prompts),
        solved=len(pool),positive=len(data),teacher=teacher,duplicate_ids=0,duplicate_outputs=0)

def publish_a(qs,pairs,flows,costs,info):
    fields=['domain','qid','band','both','quart','pair_id','role','E',*SW]
    public=[]
    for z in sorted(qs.values(),key=lambda z:z['qid']):
        row={k:z[k] for k in fields}
        row.update({k+'_k':z['k'][k] for k in RULES if k!='Full'})
        public.append(row)
    csvout(R/'allocation.csv',public)
    csvout(R/'exchange.csv',[dict({k:p[k] for k in ['domain','pair_id','d2_ok','cost_ok','d4_ok','E',*SW]},
        a=qs[p['a']]['qid'],b=qs[p['b']]['qid']) for p in sorted(pairs,key=lambda p:p['pair_id'])])
    freq=Counter((z['domain'],z['n']) for z in qs.values())
    csvout(R/'frequency.csv',[dict(domain=d,n=n,questions=v) for (d,n),v in sorted(freq.items())])
    csvout(R/'flow.csv',flows)
    csvout(R/'costs.csv',costs)
    save(P/'A.json',dict(**info,flows=flows,support=support(flows),public={p.name:sha(p) for p in R.glob('*.csv')}))

def run():
    from independent import rescan
    cfg=guard('freeze')
    ev=open_stage('allocate',A,cfg)
    bundle,flow,costs,info=stage_a(RAW,A[:-1],lambda:secrets.token_hex(12))
    assert [info[k] for k in ('raw','groups','questions','solved','positive')]==[239592,14976,11916,10897,139923]
    assert [(x['N'],x['positive'],x['both']) for x in flow]==[(3670,47261,590),(7227,92662,1137)]
    assert [x['rows'] for x in costs if x['domain']=='V' and x['rule'] in ['K2','Full']]==[13840,92355]
    rescan(RAW,A[:-1],bundle,costs)
    dump('allocation.bin',bundle)
    publish_a(*bundle[-2:],flow,costs,info)
    lock('allocate',['allocation.bin','A.json']+end_stage('allocate',ev,A),'freeze')
    print(flow,flush=True)
