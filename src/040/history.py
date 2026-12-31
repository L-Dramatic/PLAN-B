"""Historical anchors. No original single-note forward passes."""
from stats import *
def lexical(d):
    if 'key' in d:
        return {k:d[k] for k in ('key','fold','A')}
    if 'z' in d:
        return {k:d[k] for k in ('x','y','z','w','type')}
    return {}
def run():
    verify('main')
    verify('build',['questions.json','oldroute.json'])
    before=read(P/'oldroute.json')
    order=list(range(8192))
    random.Random(33034).shuffle(order)
    assert order==before['order']
    inv=before['inverse']
    check_route(order,inv,8192)
    scores=[]
    with source('history',OLD).open('rb') as f:
        for j,line in enumerate(f):
            d=json.loads(line)
            i=order[j]
            assert d['tokens']==before['tokens'][i]==d['last']+1 and d['input_hash']==before['hashes'][i]
            scores.append(F.from_float(number(d['logit'])))
    v=restore(scores,order,inv,False)
    assert v==restore(scores,order,inv,True)
    old=[]
    for i in range(0,8192,8):
        gaps=[v[j]-v[j+1] for j in range(i,i+8,2)]
        assert all(gaps)
        item={}
        for m,(x,y) in zip('KS',(gaps[:2],gaps[2:])):
            item[m]=dict(x=int(x>0),y=int(y<0),both=int(x>0>y),reverse=int(y>0>x),z=sign(x-y))
        old.append(item)
    totals=[sum(q[m][k] for q in old) for m in 'KS' for k in ('both','x','y')]
    total_h=sum(q['K']['both']*q['S']['both'] for q in old)
    assert totals==[689,924,789,453,839,637] and total_h==408
    one,two=json.loads(source('history',LEX).read_bytes(),object_hook=lexical)
    assert one==two and len(one)==1024
    lex={q['key']:q for q in one}
    assert len(lex)==1024
    # The original mapping is preserved by the authorized build projection.
    questions=read(P/'questions.json')
    for q in questions:
        r=lex[q['key']]
        assert q['fold']==r['fold']
        a=r['A']
        x,y,z=a['x'],a['y'],a['z']
        assert z in (-1,0,1) and (x==y or sign(x-y)==z)
        assert a['w']==int(x>0>y)-int(y>0>x)
        assert a['type']=={(1,-1):'win',(-1,1):'reverse',(1,1):'plus',(-1,-1):'minus'}.get((x,y),'tie')
    nets=[sum(q['A']['z'] for q in one if q['fold']==f) for f in range(4)]
    assert nets==[146,116,137,131]
    assert counts([q['A']['z'] for q in one])==[768,18,238]
    assert counts([q['A']['w'] for q in one])==[372,605,47]
    cases=read(P/'results.json')[0]
    for q in cases:
        i=q['canonical']
        assert q['key']==questions[i]['key'] and q['fold']==questions[i]['fold']
        q['old']=old[i]
        q['A']=lex[q['key']]['A']
    history=[]
    diag=[]
    for f in [0,1,2,3,'all']:
        rows=[q for q in cases if f=='all' or q['fold']==f]
        def count(group,m):
            o=[q['old'][m] for q in group]
            a,b,c=counts([x['z'] for x in o])
            return dict(n=len(o),old_pos=a,old_tie=b,old_neg=c,old_both=sum(x['both'] for x in o),
                old_reverse=sum(x['reverse'] for x in o),pos=sum(q[m]['Z']==1 for q in group),
                neg=sum(q[m]['Z']==-1 for q in group),**{k:sum(q[m][k] for q in group) for k in ('W','U','G')})
        for m in 'SK':
            bins=Counter((q['old'][m]['both'],q[m]['Z'],q[m]['U']) for q in rows)
            for i,j,k in itertools.product((0,1),(-1,0,1),(0,1)):
                history.append(dict(fold=f,material=m,both=i,Z=j,U=k,n=bins[i,j,k]))
            diag.append(dict(fold=f,material=m,group='total',**count(rows,m)))
        for group in ('pos','tie','neg','reverse','rest'):
            def include(q):
                a=q['A']
                if group in ('reverse','rest'):
                    return (a['w']==-1)==(group=='reverse')
                return group=={1:'pos',0:'tie',-1:'neg'}[a['z']]
            diag.append(dict(fold=f,material='S',group=group,**count(list(filter(include,rows)),'S')))
    csvout(P/'history.csv',history)
    csvout(P/'diagnostics.csv',diag)
    write(P/'linked.json',cases)
    write(P/'anchors.json',dict(F=totals,H=total_h,ties=0,A_nets=nets,A=[768,18,238,372,47]))
    seal('history',['history.csv','diagnostics.csv','linked.json','anchors.json','main.lock'])
