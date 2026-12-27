"""Second pass on original rows. No primary allocator or scorer imports."""
from common import *
import heapq

def rescan(root,parts,bundle,items):
    data,pool,_,ids=bundle
    qs={q:items[v] for q,v in ids.items()}
    heap=defaultdict(list)
    counter=0
    for file in parts:
        for i,r in enumerate(rows(root/file)):
            if r['score']==0:
                continue
            q=r.get('question_key') or r['input']
            digest=hashlib.sha256(json.dumps([r['step'],r['uid'],r['input'],r['output']],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
            t=next(float(r[k]) for k in ['behavior_logp_mean','rollout_logp_mean','logp_mean'] if r.get(k) not in [None,''])
            length=int(r['prompt_length'])+int(r['response_length'])
            assert (data[counter]['cid'],data[counter]['c'],data[counter]['t'])==(digest,length,t)
            heapq.heappush(heap[q],(-t,int(r['step']),i,counter,length))
            counter+=1
    assert counter==len(data) and heap.keys()==pool.keys()==qs.keys()
    ordered={q:[heapq.heappop(x) for _ in range(len(x))] for q,x in heap.items()}
    for q,x in ordered.items():
        z=qs[q]
        code=int(hashlib.sha256(b'PLAN-B-022-v1|'+q.encode()).hexdigest(),16)
        assert z["h"]==code and z['domain']==('V' if code%3 else 'C')
        assert [u[3] for u in x]==pool[q]
        assert z['band']==next(k for n,k in zip([1,2,3,7,15,math.inf],BANDS) if len(x)<=n)
    alt={}
    for dom in 'CV':
        def digest(q,name):
            return int(hashlib.sha256(('PLAN-B-024-'+name+'-v1|'+q).encode()).hexdigest(),16)
        keys=[q for q in ordered if qs[q]['domain']==dom]
        by=sorted(keys,key=lambda q:digest(q,'block'))
        used=set()
        deck=[]
        for i in range(0,len(by),64):
            chunk=by[i:i+64]
            bid=qs[chunk[0]]['batch_id']
            assert bid not in used
            used.add(bid)
            for q in chunk:
                z=qs[q]
                order=ordered[q]
                assert z['batch_id']==bid and z['hash']==digest(q,'control')
                neg=[F(u[0]) for u in order[:4]]
                ix=[u[3] for u in order]
                c=[u[4] for u in order]
                assert c==z['cost'] and z['n']==len(ix)
                alt[ids[q]]=dict(bid=bid,h=z['h'],control=z['hash'],ix=ix,c=c,neg=neg)
                if len(ix)>=4:
                    deck.append((neg[1]-neg[0],z['h'],q))
        for j,(_,_,q) in enumerate(sorted(deck)):
            assert qs[q]['quart']==1+4*j//len(deck)
    return alt

def compare(alt,plans,scores=None,flags=None):
    groups=defaultdict(list)
    for q,z in alt.items():
        groups[z['bid']].append(q)
    for k,(depths,attempts) in plans.items():
        cap={'K2':2,'K4':4,'Full':math.inf}.get(k,3)
        expected={q:min(cap,len(z['ix'])) if len(z['ix'])>1 else 0 for q,z in alt.items()}
        events=[]
        for bid,group in groups.items():
            if k in SW:
                low,high=[],[]
                for q in group:
                    z=alt[q]
                    if len(z['ix'])<4:
                        continue
                    if k in DYN:
                        left,right=[F(scores[j][0]) for j in z['ix'][:2]]
                        f=int(right>left)
                        assert f==flags[q]
                    if k=='Gap':
                        give=recv=abs(right-left)
                    elif k=='Flip':
                        give=recv=int(left>=right)
                    elif k=='Hash':
                        give=recv=z['control']
                    else:
                        ref=f if k=='P24' else int(k=='T2ref')
                        give,recv=[v-z['neg'][ref] for v in z['neg'][2:]]
                    low.append((recv,z['h'],q))
                    high.append((-give,-z['h'],q))
                heapq.heapify(low)
                heapq.heapify(high)
                for _ in range(len(low)//2):
                    v,_,a=heapq.heappop(low)
                    w,_,b=heapq.heappop(high)
                    if v+w>=0:
                        events.append((bid,a,b,0,None))
                        break
                    cheap=int(alt[a]['c'][3]<=alt[b]['c'][2])
                    events.append((bid,a,b,1,cheap))
                    if cheap:
                        expected[a]=4
                        expected[b]=2
            if k in SW+['K3']:
                nr=sum(expected[q] for q in group)
                budget=sum(min(3,len(alt[q]['ix'])) for q in group if len(alt[q]['ix'])>=2)
                assert nr==budget
                assert sum(sum(alt[q]['c'][:expected[q]]) for q in group)<=sum(sum(alt[q]['c'][:3]) for q in group if len(alt[q]['ix'])>=2)
        assert expected==depths and sorted(events)==sorted(map(tuple,attempts))

def occurrences(path,data):
    ref={}
    count=Counter()
    for i,x in enumerate(data):
        c=x['cid']
        ref[c,count[c]]=i
        count[c]+=1
    other={}
    count.clear()
    with path.open('r',encoding='utf8') as f:
        for pos,text in enumerate(f):
            r=json.loads(text)
            c=r['candidate_id']
            other[ref.pop((c,count[c]))]=float(r['student_logp_mean']),pos
            count[c]+=1
    assert not ref
    return other

def independent_eval(alt,scores,plans,selected):
    # Score-order traversal, independent of the paid-prefix result.
    full={}
    for q,z in alt.items():
        seq=z['ix']
        order=sorted(range(len(seq)),key=lambda i:(-scores[seq[i]][0],scores[seq[i]][1]))
        best=order[0]
        assert len(seq)==1 or scores[seq[best]][0]>scores[seq[order[1]]][0]
        for k,(depths,_) in plans.items():
            if k=='Full':
                continue
            t=max(1,depths[q])
            expected=next(x for x in order if x<t)
            assert selected[k][q]==expected+1 and (expected==best)==(best<t)
        full[q]=best+1
    return full
