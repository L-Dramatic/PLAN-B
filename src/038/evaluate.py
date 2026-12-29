"""Connect directions and IF only after blind seal. Restore and seal references first."""
from edges import *
import baseline
from metrics import main_tables,equivalent,diagnostics,features,ARMS

def old_B():
    result={}
    with source('edges.jsonl','035').open('rb') as f:
        for raw in f:
            if not re.search(rb'"model"\s*:\s*"[0-3]_native_S"',raw):
                continue
            text=raw.decode()
            def take(name):
                m=re.search('"'+name+r'"\s*:\s*',text)
                return json.JSONDecoder().raw_decode(text,m.end())[0]
            index=(take('model'),take('group'))
            assert index not in result
            result[index]={k:take(k) for k in ('g','direct','credit2','mean')}
    assert len(result)==640
    return result

def ledger(groups,g,d,arm,fold,expected=None):
    result=[]
    values=[]
    alt=[]
    offset=0
    correct=ties=0
    for key,size in groups:
        a,b=g[offset:offset+size],d[offset:offset+size]
        assert len(a)==len(b)==size and size>0
        c=[2 if v>0 else int(v==0) for v in a]
        credit=F(sum(c),2*size)
        rev=sum((F(1) if v>0 else F(1,2) if v==0 else F(0)) for v in reversed(b))/size
        assert credit==rev
        if expected is not None:
            assert expected[key]==c
        correct+=c.count(2)
        ties+=c.count(1)
        offset+=size
        values.append(credit)
        alt.append(rev)
        result.append(dict(group=key,arm=arm,fold=fold,g=a,direct=b,credit2=c,mean=credit))
    assert offset==len(g)==len(d)
    n=len(groups)
    return result,values,alt,dict(arm=arm,fold=fold,n=n,edges=offset,correct=correct,ties=ties,mean=sum(values)/n)

def pool_if(arm,guards,second,rows):
    values=[guards[arm,f] for f in range(4)]
    a=average(values)
    b=[sum(z,F(0))/4 for z in zip(*(second[arm,f] for f in reversed(range(4))),strict=True)]
    assert a==b and len(a)==160
    guards[arm,'all']=a
    second[arm,'all']=b
    rows.append(dict(arm=arm,fold='all',n=160,edges=1777,correct='NA',ties='NA',mean=sum(a)/160))

def recover037(pool,groups,guards,second,entries,rows):
    from metrics import frequency,METRICS
    def projection(d):
        if 'data' in d:
            return dict(key=d['key'],fold=d['fold'],data={k:d['data'][k] for k in 'BMX'})
        return {k:v for k,v in d.items() if k in ('B','M','X','g','direct')}
    data=json.loads(source('scored.json','037').read_bytes(),object_hook=projection)
    bykey={r['key']:r for r in data}
    assert len(bykey)==len(data)==len(pool)==1024
    for q in pool:
        row=bykey[q['key']]
        assert row['fold']==q['fold']
        q['lengths']=q.pop('L')
        for arm in 'BMX':
            v=row['data'][arm]
            if arm=='B':
                assert all(v[k]==q['data']['B'][k] for k in ('g','direct'))
            else:
                q['data'][arm]=v
            assert len(v['g'])==len(v['direct'])==4
            match(np.array(v['g']),np.array(v['direct']))
            assert features(v['g'])==features(v['direct'],True)
    def table(name):
        with (PRIOR/(name+'.csv')).open(encoding='utf8') as f:
            return list(csv.DictReader(f))
    for path in ('g','direct'):
        for q in pool:
            for h in 'BMX':
                q[h]=features(q['data'][h][path],path=='direct')
        for name,fields in [('joint','KS'),('s8','S')]:
            cells=[dict(path=path,**item) for f in range(4) for item in
                frequency(baseline.scope(pool,f),f,list(baseline.product('BMX',fields)))]
            assert [{k:str(v) for k,v in r.items()} for r in cells]==[x for x in table(name) if x['path']==path]
        for h,target in zip('BMX',[(837,650,612),(833,654,618),(832,651,613)]):
            values=[q[h] for q in pool]
            assert tuple(sum(v[m] for v in values) for m in 'KSH')==target
            [ref]=[x for x in table('summary') if x['path']==path and x['arm']==h]
            for m in METRICS:
                assert sum(v[m] for v in values)==F(ref[m])==1024*F(ref[m+'_rate'])
            for m,t in baseline.product('KS',baseline.labels):
                assert sum(v[m+'T']==t for v in values)==int(ref[m+'_'+t])
    def if_only(r):
        if r.get('arm')=='M':
            return {k:r[k] for k in ('fold','group','g','direct','credit2','mean')}
        return None
    data=[r for r in json.loads(source('IF.json','037').read_bytes(),object_hook=if_only) if r]
    lookup={(r['fold'],r['group']):r for r in data}
    assert len(data)==len(lookup)==640
    for f in range(4):
        z,d,exp=[],[],{}
        for key,size in groups:
            item=lookup[f,key]
            assert len(item['g'])==len(item['direct'])==len(item['credit2'])==size
            z+=item['g']
            d+=item['direct']
            exp[key]=item['credit2']
            assert F(sum(exp[key]),2*size)==F(item['mean'])
        match(np.array(z),np.array(d))
        parts,guards['M',f],second['M',f],row=ledger(groups,z,d,'M',f,exp)
        entries+=parts
        rows.append(row)
    pool_if('M',guards,second,rows)
    assert rows[-1]['mean']==F(1669037549,2979744768)
    for row in rows:
        [ref]=[r for r in table('guard') if r['arm']==row['arm'] and r['fold']==str(row['fold'])]
        assert ref=={k:str(v) for k,v in row.items()}

def refs(layout,guard_map,G,G2):
    require_score()
    meta=(list(zip(layout['keys'],layout['criteria'],strict=True)),layout['length'],layout['tokens'])
    with source('questions.jsonl','035').open('rb') as f:
        pool,info=baseline.restore(meta,(json.loads(line,object_hook=lambda r:{k:v for k,v in r.items() if k in
            ('key','model','g','direct','K','S','H','codes','types','mean','state')}) for line in f))
    baseline.reconcile(pool,HIST,info)
    for i,q in enumerate(pool):
        assert i in layout['routes'][q['fold']]['eval']
        q['data']['B']=q['data']['nativeS']
        q['data']['R']=q['data']['nativeK']
    def count(arm,metric,f='all'):
        return sum(q['data'][arm][metric] for q in baseline.scope(pool,f))
    assert [count('B',m) for m in 'KSH']==[837,650,612] and count('R','K')==858
    assert [count('B','K',i) for i in range(4)]==[210,202,204,221]
    assert [count('B','S',i) for i in range(4)]==[164,152,164,170]
    edges=edge_projection()
    prior=old_B()
    links=[]
    alt=[]
    groups=[]
    offset=0
    for m in guard_map['keys']:
        key=m['group']
        pairs,_=edges[key]
        assert m['start']==offset
        offset+=len(m['order'])
        x,y=group_edges(m,pairs)
        links+=x
        alt+=y
        groups.append((key,len(x)))
    assert len(groups)==len(dict(groups))==160 and offset==1161 and len(set(links))==len(links)==1777
    g,d,_=pair_gaps(G[:,0],G2,links,alt,None)
    entries,v,w,summary=ledger(groups,g.tolist(),d.tolist(),'A','all',{k:t[1] for k,t in edges.items()})
    assert summary['mean']==F(995461721,1773657600)
    rows=[summary]
    guards={('A','all'):v}
    second={('A','all'):w}
    with (HIST/'guard.csv').open(encoding='utf8') as file:
        old={r['model']:r for r in csv.DictReader(file)}
    for i in range(4):
        model=f'{i}_native_S'
        z=[]
        u=[]
        exp={}
        for key,size in groups:
            item=prior[model,key]
            assert len(item['g'])==len(item['direct'])==len(item['credit2'])==size
            z+=item['g']
            u+=item['direct']
            exp[key]=item['credit2']
            assert F(sum(exp[key]),2*size)==F(item['mean'])
        match(np.array(z),np.array(u))
        parts,guards['B',i],second['B',i],row=ledger(groups,z,u,'B',i,exp)
        assert row['mean']==F(old[model]['mean']) and row['correct']==int(old[model]['correct']) and row['ties']==int(old[model]['ties'])
        entries+=parts
        rows.append(row)
    pool_if('B',guards,second,rows)
    assert rows[-1]['mean']==F(84542749747,148987238400)
    assert F(old['A']['mean'])==summary['mean']
    recover037(pool,groups,guards,second,entries,rows)
    write(P/'reference.json',dict(info=info,pool=pool,edges=edges,links=links,ledger=entries,IF=rows))
    write(P/'restored.json',dict(**info,A=[689,453,408],B=[837,650,612],R_K=858,A_IF=summary['mean'],B_IF=rows[5]['mean'],M_IF=rows[-1]['mean'],M=[833,654,618],X=[832,651,613]))
    seal('reference',['reference.json','restored.json','opened.json','blind.lock','routing.lock'])
    return pool,groups,links,alt,guards,second,rows

def new_scores(layout,guard_map,X,G,G2,ref):
    verify('reference')
    pool,groups,links,alt,guards,second,rows=ref
    errors=[]
    edges=[]
    for f,arm in slots():
        name=tag(f,arm)
        param=params(name)
        route=layout['routes'][f]
        ids,pos=route['eval'],route['positions']
        vals=loadarr(name+'.new.scores')
        index={j:p for p,j in enumerate(pos)}
        back=[index[layout['inverse'][8*q+i]] for q in ids for i in range(8)]
        assert sorted(back)==list(range(2048))
        canonical=vals[back]
        by_id={layout['order'][j]:v for j,v in zip(pos,vals,strict=True)}
        assert np.array_equal(canonical,[by_id[h] for h in sorted(by_id)])
        pairs=[(i,i+1) for i in range(0,2048,2)]
        direct=[(8*i+j,8*i+j+1) for i in ids for j in (0,2,4,6)]
        g,d,r=pair_gaps(canonical,X,pairs,direct,param)
        assert r['n']==1024
        errors.append(dict(model=name,feed='new',**r))
        for i,a,b in zip(ids,g.reshape(-1,4).tolist(),d.reshape(-1,4).tolist(),strict=True):
            q=pool[i]
            assert q['fold']==f and arm not in q['data'] and features(a)==features(b,True)
            q['data'][arm]=dict(g=a,direct=b)
        y,_=restore(loadarr(name+'.guard.scores'),guard_map)
        g,d,r=pair_gaps(y,G2,links,alt,param)
        assert r['n']==1777
        errors.append(dict(model=name,feed='guard',**r))
        entries,guards[arm,f],second[arm,f],line=ledger(groups,g.tolist(),d.tolist(),arm,f)
        rows.append(line)
        edges+=entries
    assert sum(x['n'] for x in errors)==33612
    for arm in 'PJL':
        pool_if(arm,guards,second,rows)
    assert guards==second
    write(P/'IF.json',edges)
    for r in rows:
        k=(r['arm'],r['fold'])
        r.update(total=sum(guards[k]),squares=sum(v*v for v in guards[k]))
        assert r['squares']==sum(v*v for v in second[k])
    csvout(P/'guard.csv',rows)
    csvout(P/'gaps.csv',errors)
    return pool,guards,second

def export(primary,other):
    files=[]
    for table,rows in primary.items():
        dest=table+'.csv'
        data=[dict(path=p,**r) for p,source_table in [('g',rows),('direct',other[table])] for r in source_table]
        csvout(P/dest,data)
        files.append(dest)
    return files

def run():
    lock()
    require_score()
    verify('routing')
    write(P/'opened.json',dict(at=now()))
    layout=read(P/'new.layout')
    m=read(P/'guard.layout')
    G,G2=restore(loadarr('guard.physical'),m)
    ref=refs(layout,m,G,G2)
    _,X=restore(loadarr('new.physical'),layout)
    pool,guards,second=new_scores(layout,m,X,G,G2,ref)
    main=main_tables(pool,guards,'g')
    check=main_tables(pool,second,'direct')
    equivalent(main,check)
    write(P/'scored.json',pool)
    files=export(main,check)
    seal('main',files+['reference.lock','IF.json','guard.csv','gaps.csv','scored.json'])
    verify('main')
    diag=diagnostics(pool,'g',True)
    alt=diagnostics(pool,'direct',True)
    equivalent(diag,alt,True)
    examples={}
    with (P/'questions.jsonl').open('x',encoding='utf8') as file:
        for q in sorted(pool,key=lambda r:r['key'].encode()):
            for arm in ARMS:
                for m in 'KS':
                    a,b=[q[k+'_detail'][arm][m] for k in ('g','direct')]
                    assert (a['cls'],a['side'])==(b['cls'],b['side'])
            put(file,q)
            for ref in 'BMPL':
                for m in 'KS':
                    code=tuple(q['J'][v]-q[ref][v] for v in 'KS')
                    if m=='K':
                        witness=examples.setdefault(ref+'_cross_'+str(code),[])
                        if len(witness)<5:
                            witness.append(q['key'])
                    move=''.join(q['g_detail'][k][m]['cls'] for k in (ref,'J'))
                    vals=examples.setdefault(ref+'_'+m+'_'+move,[])
                    if len(vals)<5:
                        vals.append(q['key'])
    write(P/'examples.json',examples)
    files=export(diag,alt)
    seal('analysis',files+['questions.jsonl','examples.json','main.lock'])
    print('PASS',main['decision'])
