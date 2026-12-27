"""Individual student scoring. The selector only sees the local query response."""
from common import *
from allocate import number,official
from independent import occurrences,rankings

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

def rerank(first,response):
    if not response:
        return first
    return max(response,key=lambda i:(response[i][0],-response[i][1]))

def query(ids,k,scores):
    assert k==0 or 2<=k<=len(ids)
    response={j:scores[j] for j in ids[:k]}
    assert len(response)==k
    return rerank(ids[0],response)

def stage_b(bundle,path,official_path,student,costs):
    data,pool,prompts,h,qs,pairs=bundle
    scores=align(rows(path),data)
    occurrences(path,data,scores)
    paid=defaultdict(Counter)
    choices={}
    for q,ids in pool.items():
        z=qs[q]
        choices[q]={}
        for k in RULES:
            if k=='U':
                continue
            n=z['k'][k]
            choices[q][k]=(n,query(ids,n,scores))
            paid[z['domain'],k]['rows']+=n
            paid[z['domain'],k]['proxy']+=sum(data[i]['c'] for i in ids[:n])
        # Exact U: both possible masks, charged by their marginal probabilities.
        for name,p in [('K2',1-z['U']),('D',z['U'])]:
            n,answer=choices[q][name]
            assert query(ids,n,scores)==answer
            paid[z['domain'],'U']['rows']+=p*n
            paid[z['domain'],'U']['proxy']+=p*sum(data[i]['c'] for i in ids[:n])
    for r in costs:
        assert all(paid[r['domain'],r['rule']][f]==F(r[f]) for f in ['rows','proxy'])
    win={q:z['Full'][1] for q,z in choices.items()}
    matched=official(official_path,win,data,prompts,scores)
    output={}
    for q,ids in pool.items():
        best=win[q]
        rank=rankings(ids,scores,choices[q])
        assert sum(scores[i][0]==scores[best][0] for i in ids)==1
        result=dict(rank=rank)
        for k,(n,y) in choices[q].items():
            j=scores[best][0]-scores[y][0]
            hit=int(data[y]['out']==data[best]['out'])
            assert hit==(y==best)==(j==0)==(rank<=max(n,1)) and j>=0
            result[k]=dict(H=hit,strict=int(y==best),near=int(j<=.005),exact=int(j==0),J=j)
        assert all(result[x]['J']>=result[y]['J'] for x,y in zip(['R','K2','K4','K8'],['K2','K4','K8','Full']))
        output[q]=result
    v=[r for q,r in output.items() if qs[q]['domain']=='V']
    return (scores,choices,output),dict(student=student,rows=len(scores),official=matched,verified_occurrences=len(scores),
        rank_checked=len(win),ties=0,paid_verified=True,V_R=sum(x['R']['H'] for x in v),
        V2_R=sum(r['R']['H'] for q,r in output.items() if qs[q]['domain']=='V' and qs[q]['both']))

def run(j):
    stage='B'+str(j)
    prev='A' if not j else 'B'+str(j-1)
    cfg=guard(prev)
    info=read(P/'A.json')
    assert info['support'] and support(info['flows']) and not (P/(stage+'.lock.json')).exists()
    assert all(sha(R/k)==v for k,v in info['public'].items())
    allowed=B[2*j:2*j+2]
    ev=open_stage(stage,allowed,cfg)
    with (R/'costs.csv').open() as f:
        costs=list(csv.DictReader(f))
    packed,stats=stage_b(load('allocation.bin'),RAW/allowed[0],RAW/allowed[1],STUDENTS[j],costs)
    assert stats['rows']==139923 and stats['official']['matches']==10897
    assert stats['V_R']==[3180,4346,4812,4136][j] and stats['V2_R']==[354,580,619,534][j]
    dump(stage+'.bin',packed)
    save(P/(stage+'.json'),stats)
    lock(stage,[stage+'.bin',stage+'.json']+end_stage(stage,ev,allowed),prev)
    print(stats)
