"""Independent verification from physical JSONL, no primary winner functions."""
from common import *
from collections import defaultdict,Counter
from fractions import Fraction as F

def alternative(answers,act,visits,ix,thresholds,tab):
    sides=defaultdict(lambda:[[],[]])
    seen=defaultdict(set)
    h={}
    serial=0
    mult=Counter()
    byid={}
    for step,filename in enumerate(A[:-1],1):
        with raw(filename).open(encoding='utf8') as stream:
            for line in stream:
                r=json.loads(line)
                q=r.get('question_key') or r['input']
                seen[q].add(step)
                if r['score']!=1:
                    continue
                a=answers[serial]
                name=hashlib.sha256(json.dumps([r['step'],r['uid'],r['input'],r['output']],separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
                value=next(float(r[k]) for k in ('behavior_logp_mean','rollout_logp_mean','logp_mean') if r.get(k) not in ('',None))
                size=len(r['output']) if ix==6 else r['response_length']
                assert (a[0],a[1],a[2],a[3],a[4],a[ix])==(q,step,name,r['output'].encode(),value,size)
                byid[name,mult[name]]=serial
                mult[name]+=1
                sides[q][step//118].append((-value,step,serial,size))
                serial+=1
    assert serial==len(answers) and seen==visits and set(act)==set(sides)
    for q in seen:
        h[q]=int(hashlib.sha256(b'PLAN-B-022-v1|'+q.encode('utf8')).hexdigest(),16)
    cal=[]
    test={}
    for q,(es,ls) in sides.items():
        z=act[q]
        assert (z['nE'],z['nL'],z['V'])==(len(es),len(ls),h[q]%3 in [1,2])
        for side,k in [(es,'e'),(ls,'l')]:
            assert z[k]==(min(side)[2] if side else None)
        if es and ls:
            e,l=min(es),min(ls)
            x,y=F(-e[0]),F(-l[0])
            if not h[q]%3:
                cal.append((x,y))
            else:
                test[q]=y-x,e,l,len(es),len(ls)
    if len(cal)<128 or len(test)<256:
        assert not thresholds
        return byid
    def mid(seq):
        data=sorted(seq)
        return (data[(len(data)-1)//2]+data[len(data)//2])/2
    p=mid(y-x for x,y in cal)
    m=mid(y for x,y in cal)-mid(x for x,y in cal)
    assert thresholds=={'P':str(p),'M':str(m)}
    groups=defaultdict(list)
    for q,z in act.items():
        if not z['V']:
            continue
        if q not in test:
            assert set(z['rules'].values())=={int(z['l'] is not None)}
            continue
        g,e,l,n,b=test[q]
        r=int(min(e,l)==l)
        assert z['gap']==g
        checks=dict(P=int(g>p),R=r,E=0,L=1,S=int((l[3],*l)<(e[3],*e)),G=int((-l[3],*l)<(-e[3],*e)),
                    N=int((-b,*l)<(-n,*e)),M=int(g>m),U=F(1,2))
        assert all(z['rules'][a]==v for a,v in checks.items())
        cell=str(1+int(e[1]>=60))+str(1+int(l[1]>=177))
        name=cell+('E' if n>b else 'T' if n==b else 'L')
        assert (z['cell'],z['group'])==(cell,name)
        groups[name].append(q)
    for name,(n,b) in tab.items():
        qs=groups[name]
        assert len(qs)==n and sum(test[q][0]>p for q in qs)==b
        assert all(act[q]['rules']['Q']*n==b for q in qs)
    for name in [None,*CELLS]:
        qs=sorted((test[q][0],h[q],q) for q in test if not name or act[q]['cell']==name)
        for i,(_,_,q) in enumerate(qs):
            assert act[q]['local' if name else 'bin']==1+(i*4)//len(qs)
    return byid

def audit_student(path,byid,answers,expected,win,official):
    occurrence=Counter()
    best={}
    count=0
    with path.open('rb') as f:
        for i,line in enumerate(f):
            r=json.loads(line)
            key=r['candidate_id']
            j=byid[key,occurrence[key]]
            occurrence[key]+=1
            value=float(r['student_logp_mean'])
            assert expected[j]==value
            q=answers[j][0]
            item=(value,-i,j)
            if q not in best or item>best[q]:
                best[q]=item
            count+=1
    assert count==len(answers) and {q:v[2] for q,v in best.items()}==win
    with official.open('rb') as f:
        for line in f:
            r=json.loads(line)
            q=r.get('question_key') or r['input']
            value,_,j=best.pop(q)
            a=answers[j]
            assert (a[7],a[8],a[3])==(r['uid'],r['step'],r['output'].encode())
            assert float(r.get('student_logp_mean',r.get('student_logp')))==value
    assert not best
