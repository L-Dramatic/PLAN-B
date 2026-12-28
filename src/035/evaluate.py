"""Only the locked-prediction stage connects directions and preference edges."""
from common import *
from predict import params,match
from prepare import restore
from metrics import *
import audit, re
import numpy as np

def edge_projection():
    edges={}
    decode=json.JSONDecoder().raw_decode
    with source('edges.jsonl').open('rb') as stream:
        for raw in stream:
            if not re.search(rb'"head"\s*:\s*"A"',raw):
                continue
            # Only deserialize the three fields authorized for A.
            text=raw.decode()
            def field(k):
                m=re.search('"'+k+r'"\s*:\s*',text)
                return decode(text,m.end())[0]
            key=field('group')
            assert key not in edges
            edges[key]=(list(map(tuple,field('pairs'))),field('credit2'))
    assert len(edges)==160
    return edges

def group_edges(m,pairs):
    assert sorted(m['order'])==list(range(len(m['order'])))
    lookup={index:m['start']+i for i,index in enumerate(m['order'])}
    assert all(m['inverse'][j]==i for i,j in enumerate(m['order']))
    assert len(pairs)==len(set(pairs))>0
    direct=[]
    second=[]
    for a,b in pairs:
        assert a!=b and a in lookup and b in lookup
        direct.append((m['start']+m['inverse'][a],m['start']+m['inverse'][b]))
        second.append((lookup[a],lookup[b]))
    assert direct==second
    return direct,second

def gaps(x,edges,param):
    i,j=np.array(edges).T
    z=x[i]-x[j]
    if param is None:
        return z[:,0]
    r,k,w=param
    return z[:,0]/r+np.einsum('ij,j->i',z[:,1:]/k,w)

def pair_gaps(values,x,pairs,direct,params):
    i,j=np.array(pairs).T
    g=values[i]-values[j]
    alt=gaps(x,direct,params)
    return g,alt,dict(n=len(g),near=int((np.abs(g)<=1.e-6).sum()),error=match(g,alt))

def average(vectors):
    assert len(vectors)==4 and len(set(map(len,vectors)))==1
    return [sum(col)/4 for col in zip(*vectors)]

def put(f,row):
    f.write(json.dumps(row,default=str,separators=(',',':'))+'\n')

def records():
    new=read(P/'new.layout')
    guard_layout=read(P/'guard.layout')
    X=loadarr('new.physical')
    _,Xalt=restore(X,new)
    IFx=loadarr('guard.physical')
    _,IFalt=restore(IFx,guard_layout)
    graph=edge_projection()
    links=[]
    alt_links=[]
    groups=guard_layout['keys']
    assert len(groups)==len({m['group'] for m in groups})==160
    assert sum(len(m['order']) for m in groups)==1161
    offset=0
    for m in groups:
        pairs,credit=graph[m['group']]
        assert m['start']==offset and len(pairs)==len(credit)
        offset+=len(m['order'])
        e,v=group_edges(m,pairs)
        links+=e
        alt_links+=v
    assert len(links)==len(set(links))==1777
    write(P/'graph.json',graph)
    actual={}
    other={}
    agg={}
    second={}
    errors=[]
    guard_rows=[]
    with (P/'questions.jsonl').open('x') as qfile,(P/'edges.jsonl').open('x') as efile:
        for f,s,k in [(-1,'original','A')]+slots():
            key='A' if f==-1 else tag(f,s,k)
            param=params(key)
            order=list(range(1024)) if f==-1 else new['routes'][f]['eval']
            positions=list(range(8192)) if f==-1 else new['routes'][f]['positions']
            assert len(order)==(1024 if f==-1 else 256)
            vals=loadarr(key+'.new.scores')
            assert len(vals)==len(positions)
            index={j:pos for pos,j in enumerate(positions)}
            back=[index[new['inverse'][8*i+j]] for i in order for j in range(8)]
            assert sorted(back)==list(range(len(vals)))
            canonical=vals[back]
            scatter={new['order'][j]:v for j,v in zip(positions,vals)}
            assert np.array_equal(canonical,[scatter[i] for i in sorted(scatter)])
            pairs=[(i,i+1) for i in range(0,len(canonical),2)]
            direct=[(8*i+j,8*i+j+1) for i in order for j in (0,2,4,6)]
            g,alt,info=pair_gaps(canonical,Xalt,pairs,direct,param)
            errors.append(dict(model=key,feed='new',**info))
            label=(s,k)
            rows=actual.setdefault(label,[None]*1024)
            check=other.setdefault(label,[None]*1024)
            for i,v,w in zip(order,g.reshape(-1,4),alt.reshape(-1,4),strict=True):
                assert rows[i] is None
                rows[i]=classify(v.tolist())
                check[i]=audit.alternate(w.tolist())
                assert rows[i]==check[i]
                put(qfile,dict(key=new['keys'][i],model=key,g=v.tolist(),direct=w.tolist(),**rows[i]))
            y,y2=restore(loadarr(key+'.guard.scores'),guard_layout)
            v,w,info=pair_gaps(y,IFalt,links,alt_links,param)
            errors.append(dict(model=key,feed='guard',**info))
            per=[]
            alt_per=[]
            start=0
            for m in groups:
                group=m['group']
                pairs,ref=graph[group]
                end=start+len(pairs)
                raw=v[start:end].tolist()
                direct=w[start:end].tolist()
                c=[1+(a>0)-(a<0) for a in raw]
                if k=='A':
                    assert c==ref
                per.append(F(sum(c),2*len(pairs)))
                alt_per.append(sum(F(1) if a>0 else F(0) if a<0 else F(1,2) for a in reversed(direct))/len(pairs))
                assert per[-1]==alt_per[-1]
                put(efile,dict(group=group,model=key,g=raw,direct=direct,credit2=c,mean=per[-1]))
                start=end
            assert start==1777
            guard_rows.append(dict(model=key,scale=s,arm=k,fold=f,n=160,mean=sum(per)/160,edges=1777,
                                   correct=int((v>0).sum()),ties=int((v==0).sum())))
            agg.setdefault(label,[]).append(per)
            second.setdefault(label,[]).append(alt_per)
    assert [sum(r['n'] for r in errors if r['feed']==feed) for feed in ('new','guard')]==[20480,30209]
    for label,rows in actual.items():
        assert all(rows)
        s,k=label
        if k=='A':
            [v]=agg[label]
            assert sum(v)/160==F(995461721,1773657600)
            w=second[label][0]
            assert [sum(q[m] for q in rows) for m in ['K','S','H']]==[689,453,408]
            assert [[col.count(2),col.count(1)] for col in zip(*(q['codes'] for q in rows))]==[[n,0] for n in [924,789,839,637]]
        else:
            v=average(agg[label])
            w=[sum(second[label][i][j] for i in reversed(range(4)))/4 for j in range(160)]
            guard_rows.append(dict(model=s+'_'+k,scale=s,arm=k,fold='mean',n=160,mean=sum(v)/160,edges=1777,correct='',ties=''))
        assert v==w
        agg[label]=v
        second[label]=w
    csvout(P/'guard.csv',guard_rows)
    csvout(P/'gaps.csv',errors)
    return actual,other,agg,second,new

def run():
    lock()
    verify('blind')
    verify('routing')
    verify('design')
    write(P/'opened.json',dict(at=now()))
    from tables import report
    report(*records())
    seal('analysis',['opened.json','blind.lock','routing.lock','questions.jsonl','edges.jsonl','graph.json','cases.jsonl']+
          [p.name for p in sorted(P.glob('*.csv'))])
