"""A separate process can open reference links only after the joint prediction seal."""
import re
from common import *
from prepare import project_lines
from train import load,canonical,models,t
import fitcheck as b
import audit
from diagnostics import *

def history():
    layout=read(cache('032','mapping.json'))
    indices={m['start']+m['inverse'][j] for m in layout for j in range(8)}
    scores=project_lines(cache('032','scores.jsonl'),indices)
    rows=[]
    for m in layout:
        start=m['start']
        alt={}
        for pos,j in enumerate(m['order']):
            if j<8:
                rec=scores[start+pos]
                assert rec['input_hash']==m['digests'][j]
                alt[j]=float.fromhex(rec['logit'])
        raw=[float.fromhex(scores[start+i]['logit']) for i in m['inverse'][:8]]
        g=[x-y for x,y in zip(raw[::2],raw[1::2])]
        row=item(g)
        assert row==audit.reverse_item([alt[j]-alt[j+1] for j in range(0,8,2)])
        rows.append(row)
        log(P/'history.jsonl',key=m['key'],g=g,**row)
    assert len(scores)==8192 and len(rows)==1024
    old_table(rows)

def projected_edges():
    blob=cache('030','groups_scored.json').read_bytes()
    chunks=re.split(rb'"index"\s*:\s*(\d+)\s*,',blob)[1:]
    assert list(map(int,chunks[::2]))==list(range(160))
    result=[]
    for part in chunks[1::2]:
        edges=[(int(i),int(j)) for i,j in re.findall(rb'"pair"\s*:\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]',part)]
        assert len(edges)==len(set(edges))>0
        result.append(edges)
    assert sum(map(len,result))==1777
    return result

def paired_scores(key,heads,checks,links=None):
    data,layout=load(key)
    vals=read(P/(key+'.blind'))
    _,alt=canonical(data,layout)
    out={}
    if key=='new':
        pairs=list(zip(range(0,8192,2),range(1,8192,2)))
        separate=[(8*q+2*k,8*q+2*k+1) for q in range(1024) for k in range(4)]
    else:
        pairs=[]
        separate=[]
        for q,m in enumerate(layout['keys']):
            remap={idx:m['start']+j for j,idx in enumerate(m['order'])}
            for u,v in links[q]:
                assert u!=v
                pairs.append(tuple(m['start']+m['inverse'][k] for k in (u,v)))
                separate.append((remap[u],remap[v]))
    assert pairs==separate
    left,right=map(list,zip(*separate))
    for h,head in heads.items():
        y=vals[h]
        pred=[y[i] for i in layout['inverse']]
        check=[None]*len(y)
        for j,i in enumerate(layout['order']):
            check[i]=y[j]
        assert check==pred
        g=[pred[i]-pred[j] for i,j in pairs]
        direct=b.direct(alt,head,left,right)
        test=b.compare(check,direct,left,right,alt[0].tolist() if h=='A' else None)
        checks.append(dict(feed=key,head=h,**test))
        out[h]=(g,direct)
    return out,layout

def instruction(heads,checks):
    links=projected_edges()
    out,m=paired_scores('guard',heads,checks,links)
    table=[]
    for head,(g,direct) in out.items():
        parts=[]
        reverse=[]
        p=0
        for edges in links:
            end=p+len(edges)
            c=[credit(x) for x in g[p:end]]
            parts.append(F(sum(c),2*len(c)))
            reverse.append(sum((F(1) if x>0 else F(1,2) if not x else F(0)) for x in reversed(direct[p:end]))/len(edges))
            assert parts[-1]==reverse[-1]
            log(P/'edges.jsonl',group=m['keys'][len(parts)-1]['group'],head=head,pairs=edges,
                margin=g[p:end],direct=direct[p:end],credit2=c,mean=parts[-1])
            p=end
        assert p==1777
        if head=='A':
            base,alt=parts,reverse
            assert sum(base)/160==F(995461721,1773657600) and g.count(0)==0
        stats=moments(parts,base,1.96)
        delta,se=audit.check(stats,reverse,alt,1.96)
        if head=='P':
            independent=delta
        ct=Counter((credit(x),credit(y)) for x,y in zip(out['A'][0],g))
        assert ct==Counter((b.sign(x)+1,b.sign(y)+1) for x,y in zip(out['A'][1],direct))
        table.append(dict(head=head,**stats,mean=str(sum(parts)/160),edges=p,
            fixed=ct[0,2],broken=ct[2,0],ties=g.count(0),correct=sum(x>0 for x in g),
            wrong_tie=ct[0,1],right_tie=ct[2,1]))
    export('guard',table)
    return table[1],independent

def run():
    lock()
    for key in ('predictions','choice','budget','screen'):
        verify(key)
    write(P/'opened.json',dict(at=now()))
    history()
    checks=[]
    heads=models()
    out,m=paired_scores('new',heads,checks)
    allrows={}
    second={}
    summary=[]
    for h,(g,direct) in out.items():
        rows=[]
        alt=[audit.reverse_item(direct[j:j+4]) for j in range(0,4096,4)]
        for i in range(1024):
            j=i*4
            x=g[j:j+4]
            row=item(x)
            assert row==alt[i]
            rows.append(dict(**row,g=x,direct=direct[j:j+4]))
        allrows[h]=rows
        second[h]=alt
        summary.append(describe(rows,h))
        audit.summarize(alt,summary[-1])
    export('summary',summary)
    for i,key in enumerate(m['keys']):
        group={h:v[i] for h,v in allrows.items()}
        x,y=group['A'],group['P']
        log(P/'questions.jsonl',key=key['key'],lengths=m['length'][i*8:i*8+2],arms=group,
            shifts={k:metric(y,k)-metric(x,k) for k in ['K','S','mean','H']})
        tags=[k for k in ['K','S','H'] if metric(x,k)!=metric(y,k)]
        if y['S']=='reverse' or tags or max(abs(v) for v in y['g'])==max(map(abs,out['P'][0])):
            log(P/'cases.jsonl',key=key['key'],tags=tags,A=x,P=y)
    transitions(allrows,second)
    decomposition(allrows)
    lengths(allrows,m['length'])
    main,desc,ref,other=paired(allrows,second)
    check,delta=instruction(heads,checks)
    export('verification',checks)
    decision=changes(main,desc,check)
    audit.decide(ref,other,delta,decision)
    export('decision',[decision])
    seal('analysis',['predictions.lock','opened.json','history.jsonl','edges.jsonl','questions.jsonl','cases.jsonl']+
         [f.name for f in sorted(P.glob('*.csv'))])
    print(decision)

if __name__=='__main__':
    with t.no_grad():
        cpu()
        meter('evaluate',run)
