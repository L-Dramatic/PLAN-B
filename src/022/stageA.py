from choice import *
from alternate import alternative

if __name__=='__main__':
    guard('A')
    a,pool,prompts,visits,ng,length,flags=parse()
    win={q:max(ids,key=lambda i:a[i][4]) for q,ids in pool.items()}
    check=check_official(TEACH,win,a,prompts)
    history=history_rows(a,pool,visits,win)
    digest={q:split(q) for q in prompts}
    qid={q:secrets.token_hex(12) for q in prompts}
    assert len(set(qid.values()))==len(qid) and len(set(digest.values()))==len(qid)
    ix=5 if length else 6
    t,c,v,thresholds,tab=actions(a,pool,ix,digest)
    assert not set(c)&set(v)
    for q,r in t.items():
        assert win[q]==(r['l'] if r['e'] is None or (r['l'] is not None and a[r['l']][4]>a[r['e']][4]) else r['e'])
    byid=alternative(a,t,visits,ix,thresholds,tab)
    flow=summarize(a,pool,visits,t,digest)
    support=dict(questions=len(prompts),groups=ng,visits=sum(map(len,visits.values())),multi=sum(len(w)>1 for w in visits.values()),
      positive=len(a),negative=239592-len(a),solved=len(pool),zero=len(prompts)-len(pool),
      length='response_length' if length else 'Unicode',flags=flags,check=check,
      duplicate_ids=sum(i>0 for key,i in byid),C2=len(c),V2=len(v),Vplus=sum(z['V'] for z in t.values()),
      passed=len(c)>=128 and len(v)>=256,thresholds=thresholds,Q=tab)
    distributions=[]
    for name,qs in [('C2',c),('V2',v),('Vplus',[q for q,z in t.items() if z['V']])]:
        for label,func in [('positive',lambda q:len(pool[q])),('steps',lambda q:len(visits[q])),
           ('positive_steps',lambda q:len({a[i][1] for i in pool[q]})),('length_sign',lambda q:t[q].get('length',NA))]:
            for value,n in Counter(map(func,qs)).items():
                distributions.append(dict(scope=name,variable=label,value=value,n=n))
    if thresholds:
        support['ties']={k:sum(t[q]['gap']==b for q in v) for k,b in [('P',F(thresholds['P'])),('M',F(thresholds['M'])),('R',0)]}
        support['late']={k:str(sum(t[q]['rules'][k] for q in v)) for k in 'PRELSGNMUQ'}
        support['overlap']=sum(t[q]['same'] for q in v)
    csvout(P/'flow.csv',flow)
    csvout(P/'anchors.csv',history)
    csvout(P/'distribution.csv',distributions)
    dump('candidates.bin',(a,pool,prompts,byid))
    dump('actions.bin',(t,qid,digest,win))
    save(P/'support.json',support)
    lock('actions',['actions.bin','support.json','candidates.bin','flow.csv','anchors.csv','distribution.csv'],'A')
    print(support)
