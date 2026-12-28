"""Scoring is gated by a joint seal of 131 x 9353 scalar predictions."""
from blind import models
from cache import features,restore
from common import *
from statistics34 import *
import torch as t
import second,re,math
from design import name
from analysis34 import aggregate,history

def edge_projection(layout):
    ref={h:{} for h in 'ABT'}
    graph={}
    with source('edges.jsonl').open('rb') as f:
        for raw in f:
            tag=re.search(rb'"head"\s*:\s*"(.)"',raw)[1].decode()
            if tag not in ref:
                continue
            row=json.loads(raw)
            key=row['group']
            assert key not in ref[tag]
            ref[tag][key]=row['credit2']
            if tag=='A':
                graph[key]=list(map(tuple,row['pairs']))
    nodes=layout['keys']
    assert len(graph)==len(nodes)==160
    pairs=[]
    check=[]
    groups=[]
    seen=set()
    for q,m in enumerate(nodes):
        k=m['group']
        assert k not in seen
        seen.add(k)
        edges=graph[k]
        assert edges and len(edges)==len(set(edges))
        lookup={pos:m['start']+j for j,pos in enumerate(m['order'])}
        assert sorted(lookup)==list(range(len(m['order'])))
        for i,j in edges:
            assert i!=j and i in lookup and j in lookup
            pairs.append((m['start']+m['inverse'][i],m['start']+m['inverse'][j]))
            check.append((lookup[i],lookup[j]))
        groups.append((k,edges))
    assert pairs==check and len(pairs)==1777
    return groups,pairs,check,ref

def score_if(g,alt,tag,links,refs):
    values=[]
    second_values=[]
    j=0
    for key,edges in links:
        end=j+len(edges)
        raw=g[j:end]
        v=[credit(x) for x in raw]
        if tag in refs:
            assert refs[tag][key]==v
        values.append(F(sum(v),2*len(edges)))
        second_values.append(sum(F(1) if x>0 else F(0) if x<0 else F(1,2) for x in reversed(alt[j:end]))/len(edges))
        assert values[-1]==second_values[-1]
        log(P/'edges.jsonl',model=tag,group=key,credit2=v,margin=raw,check=alt[j:end],mean=values[-1])
        j=end
    assert j==len(g)
    outcome=dict(model=tag,n=len(links),edges=len(g),mean=sum(values)/len(values),correct=sum(x>0 for x in g),
                 ties=g.count(0),near=sum(abs(x)<=1e-6 for x in g))
    return values,second_values,outcome

def original_questions(layout):
    old={k:[] for k in 'APBTY'}
    decoder=json.JSONDecoder()
    with source('questions.jsonl').open(encoding='utf8') as f:
        for key,line in zip(layout['keys'],f,strict=True):
            assert re.search(r'"key"\s*:\s*"(.*?)"',line)[1]==key['key']
            for tag in old:
                match=re.search('"'+tag+r'"\s*:\s*(?=\{)',line)
                arm=decoder.raw_decode(line,match.end())[0]
                k,s,c=classify(arm['g'])
                assert (k,s,c)==(arm['K'],arm['S'],arm['codes'])==second.alternate(arm['direct'])
                assert arm['H']==int(k==s=='both')
                old[tag].append((k,s,c))
    return old

def question_scores(g,alt,tag,keys,ref):
    record=dict(model=tag,n=1024)
    stats={k:[] for k in ['K','S','H','mean']}
    counts=Counter()
    for j,key in enumerate(keys):
        sl=slice(j*4,j*4+4)
        x=g[sl]
        k,s,c=classify(x)
        assert (k,s,c)==second.alternate(alt[sl])
        if tag in ref:
            assert (k,s,c)==ref[tag][j]
        for label,status in zip('KS',(k,s)):
            counts[label+'_'+status]+=1
            stats[label].append(int(status=='both'))
        stats['H'].append(int(k==s=='both'))
        stats['mean'].append(sum(c))
        for slot,code in zip(['Kx','Ky','Sx','Sy'],c):
            counts[slot+'_ok']+=int(code==2)
            counts[slot+'_tie']+=int(code==1)
        log(P/'questions.jsonl',key=key['key'],model=tag,g=x,check=alt[sl],credit2=c,K=k,S=s)
    for key in 'KS':
        for a in ['both','a','b','reverse','tie']:
            record[key+'_'+a]=counts[key+'_'+a]
        for direction in 'xy':
            for a in ['ok','tie']:
                field=key+direction+'_'+a
                record[field]=counts[field]
    record.update(H=sum(stats['H']),mean=F(sum(stats['mean']),8192),near=sum(abs(x)<=1e-6 for x in g))
    verify_stats=second.measures(alt)
    assert stats==verify_stats
    return stats,verify_stats,record

def run():
    lock()
    verify('blind')
    write(P/'scoring.json',dict(at=now()))
    heads=dict(models())
    assert len(heads)==131
    positions=list(csv.DictReader((P/'blind.csv').read_text().splitlines()))
    actual={}
    other={}
    comparisons=[]
    counts=[]
    instructions=[]
    for feed in ['new','guard']:
        s,H,m=features(feed)
        n=len(s)
        buf=bytearray((P/(feed+'.blind')).read_bytes())
        preds=t.frombuffer(buf,dtype=t.float64).reshape(131,n)
        assert t.isfinite(preds).all()
        _,a=restore(s,m)
        _,z=restore(H,m)
        if feed=='new':
            original=original_questions(m)
            history(original)
            keys=m['keys']
            primary=list(zip(range(0,n,2),range(1,n,2)))
            backup=[(8*i+2*j,8*i+2*j+1) for i in range(1024) for j in range(4)]
        else:
            links,primary,backup,refs=edge_projection(m)
            write(P/'pairs.json',links)
            means={x['head']:F(x['mean']) for x in csv.DictReader((REF/'guard.csv').read_text().splitlines()) if x['head'] in 'ABT'}
        assert primary==backup
        i,j=map(list,zip(*backup))
        diff=z[i]-z[j]
        raw=a[i]-a[j]
        for index,(key,(head,w,(r,k))) in enumerate(heads.items()):
            assert positions[index+(131 if feed=='guard' else 0)]['model']==key
            pos,scattered=restore(preds[index],m)
            v=pos.tolist()
            g=[v[l]-v[q] for l,q in primary]
            direct=raw/r if head=='A' else (diff/k)@w+(raw/r if head=='B' else 0.)
            err=(t.tensor(g)-direct).abs()
            assert (err<=1e-8*(1+direct.abs())).all() and t.equal(direct.sign(),t.tensor(g).sign()),key
            if head=='A':
                assert t.equal(raw.sign(),direct.sign())
            comparisons.append(dict(model=key,feed=feed,n=len(g),max_error=float(err.max()),near=sum(abs(x)<=1e-6 for x in g)))
            if feed=='new':
                actual[key],other[key],rec=question_scores(g,direct.tolist(),key,keys,original)
                if key in 'ABT':
                    assert (rec['K_both'],rec['S_both'],rec['H'])==dict(A=(689,453,408),B=(857,598,566),T=(858,597,565))[key]
                counts.append(rec)
            else:
                actual[key]['IF'],other[key]['IF'],rec=score_if(g,direct.tolist(),key,links,refs)
                if key in means:
                    assert rec['mean']==means[key]
                instructions.append(rec)
            if index%16==0:
                guard()
    for label,rows in [('gaps',comparisons),('guard',instructions),('counts',counts)]:
        csvout(P/(label+'.csv'),rows)
    aggregate(actual,other,counts,keys,links)
    seal('analysis',['blind.lock','scoring.json','questions.jsonl','edges.jsonl','pairs.json','details.json','cases.jsonl']+
         [f.name for f in sorted(P.glob('*.csv'))])

if __name__=='__main__':
    cpu()
    meter('score',run)
