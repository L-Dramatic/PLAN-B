"""Service owns complete caches. Allocators and rerankers run in separate interpreters."""
from common import *
from teacher import number,official
from independent import occurrences,compare,independent_eval
import secrets

def align(source,data):
    waiting=defaultdict(deque)
    for i,x in enumerate(data):
        waiting[x['cid']].append(i)
    out={}
    prev=None
    for pos,r in enumerate(source):
        src=r['source_row']
        assert type(src)==int and (prev is None or prev<src)
        prev=src
        queue=waiting[r['candidate_id']]
        assert queue
        j=queue.popleft()
        assert j not in out
        out[j]=(number(r['student_logp_mean']),pos)
    assert len(out)==len(data) and not any(waiting.values())
    return out


def prefix(ids,scores,t):
    assert t==0 or 2<=t<=len(ids)
    return [scores[i] for i in ids[:t]]

def stage_b(bundle,items,pure,path,probe=False):
    data,pool,_,ids=bundle
    scores=align(rows(path),data)
    other=occurrences(path,data)
    assert scores==other
    first={}
    flags={}
    gaps={}
    for name,ix in pool.items():
        q=ids[name]
        first[q]=prefix(ix,scores,0 if len(ix)==1 else 2)
        flags[q]=NA
        if first[q]:
            a,b=[F.from_float(x[0]) for x in first[q]]
            flags[q]=int(b>a)
            gaps[q]=str(abs(b-a))
    plans=pure.copy()
    for k in DYN:
        plans[k]=make_plan(items,k,gaps if k=='Gap' else flags,probe)
    return plans,flags,(first,scores,other)

def serve(j):
    stage='B'+str(j)
    prev='A' if j==0 else 'B'+str(j-1)
    cfg=guard(prev)
    ev=open_stage(stage,[SCORE[j]],cfg)
    plans,flags,cache=stage_b(load('teacher.bin'),load('view.bin'),load('pure.bin'),RAW/SCORE[j])
    assert len(cache[1])==139923
    dump(stage+'.bin',(plans,flags))
    dump(stage+'.cache',cache)
    lock(stage,[stage+'.bin',stage+'.cache']+end_stage(stage,ev,[SCORE[j]]),prev)

def charge(items,j,plans):
    groups=defaultdict(list)
    for q,z in items.items():
        groups[z['domain'],z['batch_id']].append(q)
    counts=[]
    for (d,b),group in sorted(groups.items()):
        for k in RULES:
            nr=tok=early=paid=0
            switches=0
            for q in group:
                z=items[q]
                t=plans[k][0][q]
                assert t==0 if z['n']==1 else 2<=t<=z['n']
                if k in SW:
                    assert t in (2,3,4) if z['n']>=4 else t==plans['K3'][0][q]
                nr+=t
                tok+=sum(z['cost'][:t])
                early+=min(t,2)
                paid+=sum(z['cost'][:min(t,2)])
                switches+=int(k in SW and t==4)
            row=dict(domain=d,batch_id=b,student=STUDENTS[j],rule=k,N=len(group),switches=switches,
                first_rows=early,extra_rows=nr-early,rows=nr,first_proxy=paid,extra_proxy=tok-paid,proxy=tok)
            counts.append(row)
    for d in 'CV':
        for k in RULES:
            rows=[r for r in counts if r['domain']==d and r['rule']==k and r['batch_id']!='all']
            if not rows:
                continue
            counts.append(dict(domain=d,batch_id='all',student=STUDENTS[j],rule=k,**{
                key:sum(r[key] for r in rows) for key in list(rows[0])[4:]}))
    refs={(x['domain'],x['batch_id']):x for x in counts if x['rule']=='K3'}
    for row in counts:
        ref=refs[row['domain'],row['batch_id']]
        row['rows_delta']=row['rows']-ref['rows']
        row['proxy_delta']=row['proxy']-ref['proxy']
        row['violations']=int(row['rule'] in SW and (row['rows_delta']!=0 or row['proxy_delta']>0))
        assert not row['violations']
    return counts

def plan_records(items,j,plans,flags,newid):
    meta=[]
    links={}
    for k in SW:
        for bid,a,b,g,c in plans[k][1]:
            assert items[a]['batch_id']==items[b]['batch_id']==bid
            pid=newid()
            sign='exchange' if c else ('cost' if g else 'gap_stop')
            r=dict(domain=items[a]['domain'],batch_id=bid,student=STUDENTS[j],rule=k,pair_id=pid,
                   a=a,b=b,gap_ok=g,cost_ok=c if g else NA,status=sign)
            if g:
                assert bool(c)==(items[a]['cost'][3]<=items[b]['cost'][2])
                for name in [a,b]:
                    assert (k,name) not in links
                    links[k,name]=r
            meta.append(r)
    public=[]
    for q,z in sorted(items.items()):
        row=dict(domain=z['domain'],batch_id=z['batch_id'],qid=q,student=STUDENTS[j],band=z['band'],f=flags[q])
        for k in RULES:
            row[k]=plans[k][0][q] if k!='Full' else 'pool'
            if k in SW:
                link=links.get((k,q),{})
                for f in ['pair_id','gap_ok','cost_ok']:
                    row[k+'_'+f]=link.get(f,NA)
        public.append(row)
    return public,meta

def seal_plans():
    guard('B3')
    items=load('view.bin')
    public,allpairs,costs=[],[],[]
    totals=Counter()
    for j in range(4):
        p,f=load('B'+str(j)+'.bin')
        pub,pairs=plan_records(items,j,p,f,lambda:secrets.token_hex(12))
        public.extend(pub)
        allpairs.extend(pairs)
        costs.extend(charge(items,j,p))
    names=set(items)|{x['batch_id'] for x in items.values()}
    assert len(names|{p['pair_id'] for p in allpairs})==len(names)+len(allpairs)
    for row in costs:
        if row['batch_id']!='all':
            continue
        d,k=row['domain'],row['rule']
        if k=='P24':
            totals[d]+=row['switches']
        if k in ['K2','K3','K4']:
            assert row['rows']=={'K2':[7038,13840],'K3':[10423,20522],'K4':[13696,26972]}[k][int(d=='V')]
    dump('transfers.bin',allpairs)
    dump('charges.bin',costs)
    # Avoid publishing the exact pool size for singleton or small tail records.
    report=[]
    for r in costs:
        t=r.copy()
        if t['N']<32:
            for key in ['first_proxy','extra_proxy','proxy','proxy_delta']:
                t[key]=NA
        report.append(t)
    csvout(R/'plans.csv',public)
    csvout(R/'costs.csv',report)
    csvout(R/'candidates.csv',sorted(allpairs,key=lambda r:r['pair_id']))
    save(P/'plans.json',dict(counts={d:totals[d] for d in 'CV'},support=support(totals),public={p.name:sha(p) for p in R.glob('*.csv')}))
    lock('plans',['plans.json','charges.bin','transfers.bin'],'B3')
    print('P24 transfers, support',totals,support(totals))

def release(bundle,plans,cache,probe=False):
    _,pool,_,ids=bundle
    first,scores,_=cache
    answers={}
    logbook={}
    for k in RULES:
        if k=='Full':
            continue
        response={}
        ledger={}
        for name,ix in pool.items():
            q=ids[name]
            t=plans[k][0][q]
            early=first[q]
            assert len(early)<=t<=len(ix)
            extra=[scores[i] for i in ix[len(early):t]]
            response[q]=early+extra
            ledger[q]=(t,len(early),len(extra),len(response[q]),0)
            assert t==len(response[q])
        answers[k]=worker('rank',response,probe)
        assert set(answers[k])==set(response)
        assert all(1<=rank<=max(1,len(response[q])) for q,rank in answers[k].items())
        logbook[k]=ledger
    return answers,logbook

def select():
    guard('plans')
    assert read(P/'plans.json')['support']
    bundle=load('teacher.bin')
    output=[]
    for j in range(4):
        tag='B'+str(j)
        p,f=load(tag+'.bin')
        selected,ledger=release(bundle,p,load(tag+'.cache'))
        name='selection'+str(j)+'.bin'
        dump(name,(selected,ledger))
        output.append(name)
    lock('select',output,'plans')

def evaluate_one(bundle,alt,plans,flags,cache,selected,path):
    data,pool,prompts,ids=bundle
    _,scores,other=cache
    compare(alt,plans,other,flags)
    ranks=independent_eval(alt,other,plans,selected)
    full={q:max(ix,key=lambda i:(scores[i][0],-scores[i][1])) for q,ix in pool.items()}
    verify=official(path,full,data,prompts,scores)
    records={}
    for q,ix in pool.items():
        h=ids[q]
        b=full[q]
        assert ix[ranks[h]-1]==b
        rec=dict(rank=ranks[h])
        for k in RULES:
            y=b if k=='Full' else ix[selected[k][h]-1]
            loss=scores[b][0]-scores[y][0]
            hit=int(data[y]['out']==data[b]['out'])
            assert hit==(y==b)==(loss==0)==(ranks[h]<=max(1,plans[k][0][h])) and loss>=0
            rec[k]=dict(H=hit,J=loss,near=int(loss<=.005),strict=int(y==b),exact=int(loss==0))
        assert rec['K4']['J']<=rec['K3']['J']<=rec['K2']['J']
        records[h]=rec
    return records,verify

def evaluate():
    cfg=guard('select')
    ev=open_stage('C',GOLD,cfg)
    alt=load('alternative.bin')
    bundle=load('teacher.bin')
    verified=[]
    paths=[]
    for j,path in enumerate(GOLD):
        tag='B'+str(j)
        p,f=load(tag+'.bin')
        output,ledger=load('selection'+str(j)+'.bin')
        result,v=evaluate_one(bundle,alt,p,f,load(tag+'.cache'),output,RAW/path)
        assert v['matches']==10897
        v.update(student=STUDENTS[j],paired=139923,top_ties=0,unauthorized=0,requests=sum(map(len,ledger.values())))
        verified.append(v)
        file='eval'+str(j)+'.bin'
        dump(file,result)
        paths.append(file)
    save(P/'C.json',verified)
    lock('C',paths+['C.json']+end_stage('C',ev,GOLD),'select')
    print('official matches',[v['matches'] for v in verified])
