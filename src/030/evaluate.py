"""Seal predicted order first. Only the second entry can access selected preference edges."""
from project import source,fields,parts,key,answer_fields
from metrics import *
from views import VIEWS

def predictions():
    lock()
    verify('forward')
    verify('samples')
    rec=[json.loads(s) for s in (P/'scores.jsonl').read_bytes().splitlines()]
    maps=read(P/'mapping.json')
    sums=Counter()
    times=Counter()
    out=[]
    for m in maps:
        start=m['start']
        scores=[]
        for j in range(len(m['order'])):
            row=rec[start+4*j:start+4*j+4]
            assert len(row)==4
            scores.append([float.fromhex(v['logit']) for v in row])
            for tag,value in zip(VIEWS,row):
                sums[tag]+=value['tokens']
                times[tag]+=value['seconds']
        values=list(map(exact,scores))
        ordered={k:sorted(range(len(scores)),key=lambda i:values[i][k],reverse=True) for k in ARMS}
        out.append(dict(order=ordered,values=values))
    assert len(rec)==read(P/'selected.json')['count']
    write(P/'predicted.json',out)
    cost=[]
    for k,keys in dict(A='A',G='G',V='V',E='E',C='AG',Cp='AV',M='AE').items():
        for name,val in dict(tokens=sum(sums[c] for c in keys),calls=len(rec)//4*len(keys),
                             seconds=sum(times[c] for c in keys)).items():
            cost.append(dict(group='cost',arm=k,metric=name,value=val))
    write(P/'cost.json',cost)
    seal('predictions',['predicted.json','cost.json'])

def labels(obj):
    x=obj['labels']
    if isinstance(x,dict):
        x=[x[k] for k in sorted(x)]
    assert isinstance(x,list) and x
    assert all(isinstance(v,(int,str,bool)) for v in x)
    return tuple(x)

def graph(z,m):
    original=list(parts(z['responses']))
    identifiers=[answer_fields(v)[0] for v in original]
    assert identifiers==m['ids'] and len(set(identifiers))==len(identifiers)
    positions={rid:i for i,rid in enumerate(identifiers)}
    vectors={}
    for i,raw in enumerate(original):
        attrs=fields(raw)
        if 'labels' in attrs:
            vectors[i]=labels(dict(labels=json.loads(attrs['labels'])))
    directed=[]
    for raw in parts(z['preference_graph']):
        edge=fields(raw)
        endpoints=[]
        for side in ['chosen','rejected']:
            endpoint=fields(edge[side])
            rid=key(json.loads(endpoint['response_id']))
            idx=positions[rid]
            if 'labels' in endpoint:
                vec=labels(dict(labels=json.loads(endpoint['labels'])))
                assert vectors.setdefault(idx,vec)==vec
            assert idx in vectors
            endpoints.append(idx)
        directed.append(tuple(endpoints))
    edges=unique_edges(directed,len(identifiers))
    return edges,vectors,len(directed)-len(edges)

def invert(m,rec,predicted):
    ordered=[None]*len(m['ids'])
    for j,idx in enumerate(m['order']):
        assert m['inverse'][idx]==j
        num=m['start']+4*j
        ordered[idx]=[float.fromhex(r['logit']) for r in rec[num:num+4]]
        assert exact(ordered[idx])=={k:F(v) for k,v in predicted['values'][j].items()}
    return ordered

def score():
    lock()
    for name in ('predictions','forward','samples','review'):
        verify(name)
    maps=read(P/'mapping.json')
    pred=read(P/'predicted.json')
    rec=[json.loads(s) for s in (P/'scores.jsonl').read_bytes().splitlines()]
    write(P/'label_open.json',dict(at=now()))
    data=source()
    groups=[]
    duplicates=0
    transitions=Counter()
    prepared=[]
    for m in maps:
        z=fields(data[m['row']])
        edges,vecs,dup=graph(z,m)
        for i,j in edges:
            assert len(vecs[i])==len(vecs[j])
            diff=[(u,v) for u,v in zip(vecs[i],vecs[j]) if u!=v]
            assert diff
            transitions.update(diff)
        prepared.append((edges,vecs))
        duplicates+=dup
    write(P/'label_checks.json',dict(duplicates=duplicates,changes=[(u,v,n) for (u,v),n in transitions.items()]))
    # Check consistency only. Do not infer or reverse any edge from label magnitudes.
    assert transitions and not any((v,u) in transitions for u,v in transitions),'opposing label directions require review'
    for q,(m,ranking,(edges,vecs)) in enumerate(zip(maps,pred,prepared,strict=True)):
        values=invert(m,rec,ranking)
        rows,av,second=score_group(values,edges)
        for e in rows:
            i,j=e['pair']
            d=sum(a!=b for a,b in zip(vecs[i],vecs[j]))
            lengths=m['original_lengths']
            e.update(labels='one' if d==1 else 'multiple',distance=d,
                     length='longer' if lengths[i]>lengths[j] else 'shorter' if lengths[i]<lengths[j] else 'same')
        groups.append(dict(index=q,edges=rows,mean=av,second=second,labels_by_id=vecs))
    write(P/'groups_scored.json',groups)
    write(P/'counterexamples.json',[q for q in groups if any(e['credit']['C']<e['credit']['A'] for e in q['edges'])])
    summary,diag,decision=aggregate(groups)
    diag.extend(read(P/'cost.json'))
    csvout(P/'summary.csv',summary)
    csvout(P/'diagnostics.csv',diag)
    csvout(P/'decision.csv',[decision])
    seal('analysis',['groups_scored.json','summary.csv','diagnostics.csv','decision.csv'])
    print(summary[0],decision,flush=True)

if __name__=='__main__':
    meter(sys.argv[1],{'predictions':predictions,'score':score}[sys.argv[1]])
