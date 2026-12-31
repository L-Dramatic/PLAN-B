"""Read only the six permitted gap vectors, after the lexical decision."""
from stats import *
HEADS='BMXPJL'
GROUPS=('1a','1b','2','3')
def project(d):
    if 'data' in d:
        return dict(key=d['key'],fold=d['fold'],data={h:d['data'][h] for h in HEADS})
    if 'direct' in d and 'g' in d:
        return dict(g=d['g'],direct=d['direct'])
    return {k:v for k,v in d.items() if k in HEADS}
def join(qs,rows):
    m={r['key']:r for r in rows}
    assert len(m)==len(rows)==len(qs)==len({q['key'] for q in qs})
    for q in qs:
        r=m[q['key']]
        assert q['fold']==r['fold']
        q['old']=r['data']
def previous(qs,path):
    for q in qs:
        for h in HEADS:
            seq=q['old'][h][path]
            assert len(seq)==4 and all(type(v)==float and math.isfinite(v) for v in seq)
            a,b,c,d=seq
            k,s=int(a>0>b),int(c>0>d)
            if path=='g':
                state='P' if s else 'O' if c>d else 'U'
            else:
                state='U' if F(c)-F(d)<=0 else 'P' if min(c,-d)>0 else 'O'
            q[h]=dict(K=k,S=s,H=k*s,order=state,signs=list(map(sign,seq)))
        if any(q[h]['S'] for h in 'BMX'):
            group='3'
        elif not all(q[h]['K'] for h in 'BMX'):
            group='2'
        else:
            group='1b' if any(q[h]['S'] for h in 'PJL') else '1a'
        q['group']=group
def verify_old(qs,path):
    def public(num,name):
        return [r for r in csvread(Path('reports')/num/(name+'.csv')) if r['path']==path]
    targets=[(837,650,612),(833,654,618),(832,651,613),(862,642,612),(858,656,624),(868,664,633)]
    totals={h:tuple(sum(q[h][m] for q in qs) for m in 'KSH') for h in HEADS}
    assert list(totals.values())==targets
    for f in [0,1,2,3,'all']:
        rows=[q for q in qs if f=='all' or q['fold']==f]
        for num,heads,table in [('037','BMX','s8'),('038','BMPJL','s32')]:
            if f!='all':
                freq=Counter(tuple(q[h]['S'] for h in heads) for q in rows)
                cells=[r for r in public(num,table) if r['fold']==str(f)]
                assert len(cells)==2**len(heads)
                for r in cells:
                    assert freq[tuple(int(r[h+'_S']) for h in heads)]==int(r['n'])
            ref=public(num,'summary' if f=='all' else 'repeat')
            for h in heads:
                [r]=[r for r in ref if r['arm']==h and r['fold']==str(f)]
                for k in 'KSH':
                    assert sum(q[h][k] for q in rows)==int(r[k])
                for j,mat in [(0,'K'),(2,'S')]:
                    states=Counter(kind(*q[h]['signs'][j:j+2]) for q in rows)
                    for state,suffix in zip(TYPES,('both','reverse','a','b','tie')):
                        assert states[state]==int(r[mat+'_'+suffix])
                for i,k in enumerate(('Kx','Ky','Sx','Sy')):
                    assert sum(q[h]['signs'][i]==(-1)**i for q in rows)==int(r[k])
        [r]=[t for t in public('038','transitions') if t['pair']=='JL' and t['fold']==str(f) and t['material']=='S']
        tr=Counter(q['L']['order']+q['J']['order'] for q in rows)
        assert all(tr[a+b]==int(r[a+b]) for a,b in product('POU',repeat=2))
    assert sum(q['J']['order']=='O' for q in qs)==328
    assert tr['PO']+tr['OP']==71 and tr['PO']+tr['OP']+tr['PU']+tr['UP']==72
    sizes=Counter(q['group'] for q in qs)
    assert sizes['1a'] in (150,151) and sizes['1a']+sizes['1b']==198 and sizes['2']==157 and sizes['3']==669
    assert [sum(q['fold']==f and q['group'].startswith('1') for q in qs) for f in range(4)]==[50,54,47,47]
    patterns=Counter((q['group'],''.join(str(q[h]['S']) for h in 'PJL')) for q in qs)
    assert [sum(patterns[g,f'{i:03b}'] for g in GROUPS[:3]) for i in range(8)]==[287,11,8,15,12,6,3,13]
    assert patterns['1b','010'] in (7,8)
    assert sum(not any(q[h]['S'] for h in HEADS) for q in qs)==287
    return totals,patterns

def bridge(x,y,a,b):
    def select(v):
        return a if v>0 else b if v<0 else 0
    return int(select(x)>0),int(select(y)<0)

def identity(x,y,a,b):
    return int(x>0>y and a>0>b)+int(y>0>x and b>0>a)

def audit(qs,path):
    previous(qs,path)
    totals,patterns=verify_old(qs,path)
    out=defaultdict(list)
    for q in qs:
        k=q['K']
        a,b=q['B']['signs'][:2]
        x,y=k['x'],k['y']
        u,v=bridge(x,y,a,b)
        q['C']=u*v
        assert q['C']==identity(x,y,a,b)
        q['base']=kind(a,b)
    assert sum(q['base']=='reverse' for q in qs)==3 and not any(q['base']=='tie' for q in qs)
    for f in [0,1,2,3,'all']:
        rows=[q for q in qs if f=='all' or q['fold']==f]
        freq=Counter((q['K']['type'],q['base']) for q in rows)
        if f!='all':
            out['bridge']+=[dict(fold=f,retrieval=t,base=h,n=freq[t,h],C=freq[t,h] if t==h and t in ('win','reverse') else 0)
                            for t,h in product(TYPES,repeat=2)]
            bins=Counter((q['K']['x'],q['K']['y'],q['base']) for q in rows)
            out['slots']+=[dict(fold=f,x=x,y=y,base=h,n=bins[x,y,h]) for x,y,h in product(V,V,TYPES)]
        answers=[bridge(q['K']['x'],q['K']['y'],*q['B']['signs'][:2]) for q in rows]
        Rn=sum(q['K']['w']==1 for q in rows)
        C=sum(q['C'] for q in rows)
        assert C==freq['win','win']+freq['reverse','reverse']
        out['retrieval'].append(dict(fold=f,R=Rn,C=C,x=sum(t[0] for t in answers),y=sum(t[1] for t in answers),
                                     aligned=freq['win','win'],reversed=freq['reverse','reverse']))
    assert C<=min(Rn+3,840)
    for group in GROUPS:
        out['groups']+=[dict(group=group,pattern=f'{i:03b}',n=patterns[group,f'{i:03b}']) for i in range(8)]
    for label in (*GROUPS,'near','other'):
        rows=[q for q in qs if (q['group'] if label in GROUPS else 'near' if q['near'] else 'other')==label]
        for h in ('A','K'):
            out['diagnostics'].append(dict(group=label,condition=h,C=sum(q['C'] for q in rows),**counts([q[h] for q in rows])))
    for z in V:
        rows=[q for q in qs if q['A']['z']==z]
        for h in 'BJL':
            ct=Counter(q[h]['order'] for q in rows)
            out['orders'].append(dict(z=z,head=h,**{v:ct[v] for v in 'POU'}))
        ct=Counter((q['L']['order'],q['J']['order']) for q in rows)
        out['transitions']+=[dict(z=z,L=a,J=b,n=ct[a,b]) for a,b in product('POU',repeat=2)]
    evidence=dict(totals=totals,first_group=sum(q['group']=='1a' for q in qs),only_J=patterns['1b','010'],
        R=Rn,C=C,bound=min(Rn+3,840),all_fail=287,JL_disagree=72,both_order=71,J_O=328)
    return dict(out),evidence

def run():
    verify('main')
    inputs=read(R/'inputs.json')['files']
    assert sha(source('history',LOCK))==inputs[LOCK]['sha256']
    assert read(safe(LOCK))['files']['scored.json']==inputs[OLD]['sha256']
    write(P/'opened.json',dict(at=now()))
    rows=json.loads(source('history',OLD).read_bytes(),object_hook=project)
    one,two=read(P/'lexical.json')
    join(one,rows)
    join(two,rows[::-1])
    out,proof=audit(one,'g')
    assert (out,proof)==audit(two,'direct')
    assert one==two
    write(P/'linked.json',one)
    write(P/'proof.json',proof)
    for name,table in out.items():
        csvout(P/(name+'.csv'),table)
    seal('history',['opened.json','linked.json','proof.json','main.lock']+[k+'.csv' for k in out])
