"""Second pass on original rows. No primary allocator or scorer imports."""
from common import *
import heapq

def rescan(root,parts,bundle,costs):
    data,pool,_,h,qs,pairs=bundle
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
        assert h[q]==code and z['domain']==('V' if code%3 else 'C')
        assert [u[3] for u in x]==pool[q]
        assert z['both']==(min(u[1] for u in x)<118<=max(u[1] for u in x))
        assert z['band']==next(k for n,k in zip([1,2,3,7,15,math.inf],BANDS) if len(x)<=n)
    for dom in 'CV':
        subset={q:x for q,x in ordered.items() if qs[q]['domain']==dom}
        deck=sorted((F(x[1][0])-F(x[0][0]),h[q],q,F(x[3][0])-F(x[0][0])) for q,x in subset.items() if len(x)>3)
        for i,(_,_,q,_) in enumerate(deck):
            assert qs[q]['quart']==1+(i*4)//len(deck)
        dq=deque(deck)
        allpairs={(r['a'],r['b']):r for r in pairs if r['domain']==dom}
        active={}
        small=set()
        while len(dq)>1:
            x,_,a,d=dq.popleft()
            y,_,b,_=dq.pop()
            r=allpairs.pop((a,b))
            cost=lambda q,i:subset[q][i][-1]
            ok=cost(a,2)+cost(a,3)<=cost(b,0)+cost(b,1)
            assert (r['cost_ok'],r['d2_ok'],r['d4_ok'],r['E'])==(ok,x<y,d<y,ok and x<y)
            if ok and x<y:
                active[a,b]=(x-y,h[a],h[b])
                if d<y:
                    small.add((a,b))
        assert not allpairs
        chosen=set(heapq.nsmallest(len(small),active,key=active.get))
        assigned={}
        for ab in active:
            for q,k in zip(ab,[4,0]):
                assigned[q]=dict(D=k,P23=k if ab in small else 2,Dm=k if ab in chosen else 2,
                                 U=F(len(small),len(active)))
        tally=defaultdict(Counter)
        for q,x in subset.items():
            n=len(x)
            a=assigned.get(q,{})
            for k,t in zip(RULES,[0,2,2,2,2,2,4,8,n]):
                m=0 if n==1 else min(n,t)
                amt=lambda count:sum(u[4] for u in x[:count])
                if k=='U' and a:
                    p=a[k]
                    nr=m+p*(a['D']-m)
                    tok=p*amt(a['D'])+(1-p)*amt(m)
                else:
                    nr=a.get(k,m)
                    tok=amt(nr)
                assert qs[q]['k'][k]==nr
                if k in SW:
                    assert qs[q][k]==(a.get(k,0) if k=='U' else nr!=m)
                tally[k]['rows']+=nr
                tally[k]['proxy']+=tok
        for r in costs:
            if r['domain']==dom:
                assert all(tally[r['rule']][k]==r[k] for k in ['rows','proxy'])

def occurrences(path,data,scores):
    lookup={}
    freq=Counter()
    for j,a in enumerate(data):
        c=a['cid']
        lookup[c,freq[c]]=j
        freq[c]+=1
    freq.clear()
    for pos,r in enumerate(rows(path)):
        c=r['candidate_id']
        j=lookup.pop((c,freq[c]))
        freq[c]+=1
        assert scores[j]==(float(r['student_logp_mean']),pos)
    assert not lookup

def rankings(ids,scores,choices):
    order=sorted(range(len(ids)),key=lambda i:(-scores[ids[i]][0],scores[ids[i]][1]))
    for k,(take,selected) in choices.items():
        assert selected==ids[next(i for i in order if i<max(1,take))]
        assert (selected==ids[order[0]])==(order[0]<max(1,take))
    return order[0]+1
