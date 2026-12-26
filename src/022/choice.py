"""A. No student data. Physical positive order is also the FIFO order."""
from common import *
from collections import defaultdict,Counter
from fractions import Fraction as F
from statistics import median
import secrets

def lines(path):
    with path.open('rb') as f:
        for b in f:
            if b.strip():
                yield json.loads(b)

def question(r):
    q=r.get('question_key') or r['input']
    assert isinstance(q,str) and q and isinstance(r['input'],str) and r['input']
    return q

def teacher(r):
    for k in ['behavior_logp_mean','rollout_logp_mean','logp_mean']:
        v=r.get(k)
        if v is not None and v!='':
            assert math.isfinite(float(v))
            return float(v)
    raise ValueError('missing T')

def positive(r):
    assert type(r['score']) in (float,int) and r['score'] in (0,1)
    if r.get('acc') is not None:
        assert r['acc']==r['score']
    return r['score']==1

def cid(r):
    payload=json.dumps([r[k] for k in ('step','uid','input','output')],ensure_ascii=False,separators=(',',':'))
    return hashlib.sha256(payload.encode()).hexdigest()

def split(q):
    return int.from_bytes(hashlib.sha256(('PLAN-B-022-v1|'+q).encode()).digest(),'big')

def parse():
    prompts={}
    inverse={}
    visits=defaultdict(set)
    groups={}
    answers=[]
    pool=defaultdict(list)
    lengths=True
    raw_n=0
    flags=Counter()
    for s,n in enumerate(A[:-1],1):
        for r in lines(raw(n)):
            assert int(r['step'])==s and r['uid'] not in (None,'')
            assert isinstance(r['output'],str)
            q=question(r)
            x=r['input']
            assert prompts.setdefault(q,x)==x and inverse.setdefault(x,q)==q
            q=inverse[x]
            u=(s,r['uid'])
            assert groups.setdefault(u,q)==q
            visits[q].add(s)
            raw_n+=1
            t=teacher(r)
            size=r.get('response_length')
            lengths &= type(size) in (int,float) and math.isfinite(size) and size>0 and int(size)==size
            for field in ['truncated','is_truncated','finish_reason','stop_reason']:
                if field in r:
                    flags[field]+=1
                    if r[field] in (True,'length','max_tokens'):
                        flags[field+'_flagged']+=1
            if positive(r):
                pool[q].append(len(answers))
                aux=tuple((k,r[k]) for k in ['score','acc','behavior_logp_mean','rollout_logp_mean','logp_mean','logp_sum','response_length','prompt_length'] if k in r)
                answers.append((q,s,cid(r),r['output'].encode(),t,size,len(r['output']),r['uid'],r['step'],aux))
        if s%20==0:
            budget()
    assert raw_n==239592 and len(pool)==10897
    return answers,dict(pool),prompts,dict(visits),len(groups),lengths,dict(flags)

def check_official(name,win,answers,prompts,values=None):
    seen=set()
    cols=Counter()
    for r in lines(raw(name)):
        q=question(r)
        assert q in win and q not in seen
        seen.add(q)
        i=win[q]
        a=answers[i]
        assert r['input']==prompts[q] and r['output'].encode()==a[3] and r['uid']==a[7] and r['step']==a[8]
        assert cid(r)==a[2] and a[0]==q
        for k,v in a[9]:
            if k in r:
                assert v==r[k]
                cols[k]+=1
        if r.get('selection_question_key') is not None:
            assert r['selection_question_key']==q
        if values is not None:
            count=0
            for k in ['student_logp','student_logp_mean','student_selection_score']:
                if r.get(k) is not None:
                    assert float(r[k])==values[i]
                    cols[k]+=1
                    count+=1
            assert count
    assert seen==set(win) and len(seen)==10897
    return dict(matched=len(seen),fields=dict(cols))

def thresholds(pairs):
    e,l=zip(*pairs)
    return median(y-x for x,y in pairs),median(l)-median(e)

def actions(answers,pool,ix,digest):
    act={}
    for q,ids in pool.items():
        sides=[[i for i in ids if (answers[i][1]>117)==late] for late in [0,1]]
        e,l=[max(side,key=lambda i:answers[i][4],default=None) for side in sides]
        both=e is not None and l is not None
        t=dict(e=e,l=l,both=both,V=bool(digest[q]%3),nE=len(sides[0]),nL=len(sides[1]))
        if both:
            x,y=answers[e],answers[l]
            t.update(cell=('1' if x[1]<=59 else '2')+('1' if y[1]<=176 else '2'),
                gap=F.from_float(y[4])-F.from_float(x[4]),length=sign(y[ix]-x[ix]),
                same=x[3]==y[3],count=sign(len(sides[1])-len(sides[0])))
        act[q]=t
    C=[q for q,t in act.items() if t['both'] and not t['V']]
    V=[q for q,t in act.items() if t['both'] and t['V']]
    if len(C)<128 or len(V)<256:
        return act,C,V,{},{}
    p,m=thresholds([(F.from_float(answers[act[q]['e']][4]),F.from_float(answers[act[q]['l']][4])) for q in C])
    cells={c+f:[] for c in CELLS for f in 'ETL'}
    for q,t in act.items():
        if not t['V']:
            continue
        if not t['both']:
            t['rules']=dict.fromkeys('PRELSGNMUQ',int(t['e'] is None))
            continue
        g=t['gap']
        r=int(g>0)
        code=t['cell']+'ETL'[t['count']+1]
        t['group']=code
        cells[code].append(q)
        t['rules']=dict(P=int(g>p),R=r,E=0,L=1,S=int(t['length']<0) if t['length'] else r,
            G=int(t['length']>0) if t['length'] else r,N=int(t['count']>0) if t['count'] else r,M=int(g>m),U=F(1,2))
    tab={}
    for group,items in cells.items():
        k=sum(act[q]['rules']['P'] for q in items)
        tab[group]=[len(items),k]
        for q in items:
            act[q]['rules']['Q']=F(k,len(items))
    for cell in ['all']+CELLS:
        qq=[q for q in V if cell=='all' or act[q]['cell']==cell]
        for i,q in enumerate(sorted(qq,key=lambda q:(act[q]['gap'],digest[q]))):
            act[q]['bin' if cell=='all' else 'local']=1+4*i//len(qq)
    return act,C,V,dict(P=str(p),M=str(m)),tab

def history_rows(answers,pool,visits,wins):
    steps=[answers[i][1] for i in wins.values()]
    table=[]
    for mode in ['all','multi_visit','multi_positive']:
        sel=[]
        for q,ids in pool.items():
            pp=[answers[i][1] for i in ids]
            valid=visits[q] if mode!='multi_positive' else set(pp)
            if mode!='all' and len(valid)<2:
                continue
            s=max(valid)
            sel.append((int(answers[wins[q]][1]==s),F(pp.count(s),len(pp))))
        n=len(sel)
        table.append(dict(scope=mode,n=n,latest=100*F(sum(v for v,u in sel),n),random=100*sum(u for v,u in sel)/n,
            mean_step=F(sum(steps),n) if mode=='all' else NA,median_step=median(steps) if mode=='all' else NA,
            early=F(100*sum(s<=117 for s in steps),n) if mode=='all' else NA))
    return table

def summarize(answers,pool,visits,act,digest):
    flow=[]
    for domain in ['all','C','V']:
        ks=[q for q in visits if domain=='all' or (digest[q]%3!=0)==(domain=='V')]
        pos=[q for q in ks if q in act]
        for label in ['solved','both','single']:
            qs=[q for q in pos if label=='solved' or act[q]['both']==(label=='both')]
            n=len(qs)
            total=sum(len(pool[q]) for q in qs)
            unique=sum(len({answers[i][3] for i in pool[q]}) for q in qs)
            flow.append(dict(domain=domain,kind=label,total_questions=len(ks),zero=len(ks)-len(pos),n=n,
                E_only=sum(act[q]['l'] is None for q in qs),L_only=sum(act[q]['e'] is None for q in qs),
                both=sum(act[q]['both'] for q in qs),positive=total,mean=F(total,n) if n else NA,
                repeated=total-unique,duplicate_pct=F(100*(total-unique),total) if total else NA,
                multivisit=sum(len(visits[q])>1 for q in qs),
                multipositive=sum(len({answers[i][1] for i in pool[q]})>1 for q in qs)))
    return flow
