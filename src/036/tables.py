"""Predefined comparisons. All primary and sensitivity effects include zeroes outside the specified set."""
from baseline import *
from exact import analyse,collections_table
from collections import defaultdict

def paired(n,p,m):
    assert n>=p+m and min(p,m)>=0
    s=p-m
    q=p+m
    e=100*s/n if n else 'NA'
    se=lo=hi=zero='NA'
    if n>1:
        se=100*math.sqrt(F(n*q-s*s,n*n*(n-1)))
        lo,hi,zero=e-1.96*se,e+1.96*se,int(not se)
    return dict(n=n,plus=p,minus=m,zero_n=n-q,net=s,squares=q,E=e,se=se,lo=lo,hi=hi,constant=zero)

def compare(rows,s,k,path,mode):
    group=[q for q in rows if q[s]['T'] and (mode!='common' or q['shared']['T'])]
    def get(q,key):
        r=q['data'][s+k][path+key]
        if mode=='far' and any(r['near']):
            return 0
        return r['stress' if mode=='stress' else 'raw']
    v=[get(q,'_result') for q in group]
    alt=Counter(get(q,'_audit') for q in reversed(group))
    assert alt==Counter(v)
    n,t=len(rows),len(group)
    m=paired(n,v.count(1),v.count(-1))
    cond=paired(t,m['plus'],m['minus'])
    return dict(T=t,inside_zero=t-m['squares'],outside=n-t,coverage=100*t/n if n else 'NA',
                conditional=cond['E'],**m)

def changes(rows,s):
    pairs=[(q['data'][s+'K'],q['data'][s+'S']) for q in rows]
    out={}
    for j,name in enumerate(('Kx','Ky','Sx','Sy','K','S','H')):
        def value(q):
            return int(q['codes'][j]==2) if j<4 else q[name]
        diffs=[value(b)-value(a) for a,b in pairs]
        out[name+'_up']=diffs.count(1)
        out[name+'_down']=diffs.count(-1)
        out[name]=sum(diffs)
    return out

def movement(pairs):
    freq=Counter(pairs)
    p,o,u='pass','ordered_fail','unordered_fail'
    a=freq[o,p]-freq[p,o]
    b=freq[u,p]-freq[p,u]
    delta=lambda f:sum(int(f(y))-int(f(x)) for x,y in pairs)
    total=delta(lambda z:z==p)
    order=delta(lambda z:z!=u)
    drift=delta(lambda z:z==o)
    assert total==a+b==order-drift
    return dict(ordered=a,unordered=b,O=order,drift=drift,gain=total,
                **{i+'_'+j:freq[x,y] for i,x in zip('POU',(p,o,u)) for j,y in zip('POU',(p,o,u))})

def transfer(pool,out):
    for s in scales:
        for f in (*folds,'other'):
            rows=scope(pool,f)
            ds=changes(rows,s)
            out['directions'].append(dict(scale=s,fold=f,n=len(rows),**ds))
            for path in paths:
                for i,mat in enumerate('KS'):
                    vals=[[q['data'][s+k] for k in 'KS'] for q in rows]
                    pairs=[tuple(w[path+'_cats'][i] for w in pair) for pair in vals]
                    alt=[tuple(w[path+'_alt'][i] for w in pair) for pair in reversed(vals)]
                    assert Counter(pairs)==Counter(alt)
                    move=movement(pairs)
                    assert move['gain']==ds[mat]
                    ties=[sum(w[path][2*i]==w[path][2*i+1] for w in vv) for vv in zip(*vals)]
                    out['transitions'].append(dict(path=path,scale=s,fold=f,material=mat,n=len(rows),
                                                   equal_K=ties[0],equal_S=ties[1],**move))
            for b,d in product(range(2),repeat=2):
                pairs=[(x,y) for x,m,y,h in (bits(q,s) for q in rows) if (m,h)==(b,d)]
                up,down,both,neither=[pairs.count(z) for z in ((0,1),(1,0),(1,1),(0,0))]
                out['cost'].append(dict(scale=s,fold=f,S_K=b,S_S=d,n=len(pairs),up=up,down=down,
                                        both=both,neither=neither,net=up-down))

def layers(pool,path,out):
    for layer,groups in dict(length=['close','other'],relative=['shorter','equal','longer'],criterion=['seen','unseen'],
                             side=['a','b'],A=states,fold=list('0123')).items():
        for label in groups:
            rows=[q for q in pool if q['layers'][layer]==label]
            m=compare(rows,'shared','S',path,'raw')
            out['strata'].append(dict(path=path,layer=layer,label=label,contribution=100*m['net']/len(pool),**m))
            if path=='g' and layer in ('length','relative','criterion'):
                out['layer_changes'].append(dict(layer=layer,label=label,n_K=len(rows),n_S=len(rows),**changes(rows,'shared')))

def risk(pool,out):
    for s,k in product(scales,'KS'):
        group=[q['data'][s+k] for q in pool if q[s]['T']]
        for path in paths:
            z=[q[path+'_result'] for q in group]
            diffs={name+'_changed':sum(q['g_result'][name]!=q['direct_result'][name] for q in group)
                   for name in ('order','raw','stress','near')}
            rec=dict(scale=s,arm=k,path=path,T=len(z),correct=sum(v['order']==1 for v in z),
                     equal=sum(v['order']==0 for v in z),reverse=sum(v['order']==-1 for v in z),
                     correct_block=sum(v['order']==1 and not v['raw'] for v in z),
                     reverse_block=sum(v['order']==-1 and not v['raw'] for v in z),
                     near=sum(any(v['near']) for v in z),**diffs)
            for i,name in enumerate(('true_edge','reverse_edge','cd','any_slot')):
                rec[name]=sum(v['near'][i] for v in z)
            out['sensitivity'].append(rec)
    for path in paths:
        pairs=[tuple(int(q['data']['shared'+k][path+'_result']['raw']==1) for k in 'KS') for q in pool if q['shared']['T']]
        for i,j in product(range(2),repeat=2):
            out['heads'].append(dict(path=path,BK=i,BS=j,n=pairs.count((i,j))))
    rest=[q for q in pool if q['shared']['J'] and not q['shared']['T']]
    for l,r in product(labels[1:],repeat=2):
        sub=[q for q in rest if tuple(q['data']['shared'+k]['types'][1] for k in 'KS')==(l,r)]
        out['outside'].append(dict(BK=l,BS=r,n=len(sub),common_wrong=sum(q['shared']['wide'] for q in sub),
                                   opposite=int({l,r}=={'a','b'})*len(sub)))

def flags(e,lo,wins,stress,native,far,a,b,close):
    return dict(nonpositive=int(e<=0),small=int(0<e<3),interval=int(lo<=0),folds=int(wins<3),
                weak_stress=int(stress<=0),weak_native=int(native<=0),weak_far=int(far<=0),
                weak_a=int(a<=0),weak_b=int(b<=0),weak_close=int(close<=0))

def decide(f,direct_fail=False,blocked=False):
    if blocked:
        return 1
    if f['nonpositive']:
        return 2
    if f['small'] or f['interval'] or f['folds']:
        return 3
    return 4 if any(f.values()) or direct_fail else 5

def verdict(out,path):
    modes={r['mode']:r for r in out['summary'] if (r['path'],r['arm'])==(path,'S') and
           (r['scale']=='shared' or r['mode']=='common')}
    wins=sum(r['net']>0 for r in out['repeat'] if (r['path'],r['scale'],r['arm'],r['mode'])==(path,'shared','S','raw'))
    sub={r['label']:r['net'] for r in out['strata'] if r['path']==path and r['layer'] in ('length','side')}
    v=modes['raw']
    values=dict(e=v['E'],lo=v['lo'],wins=wins,stress=modes['stress']['E'],native=modes['common']['E'],
                far=modes['far']['E'],a=sub['a'],b=sub['b'],close=sub['close'])
    f=flags(**values)
    return dict(path=path,**values,**f,own=decide(f)),f

def process(pool,real):
    analyse(pool)
    out=defaultdict(list)
    out['sets']=collections_table(pool,real)
    for path in paths:
        for s,k in product(scales,'KS'):
            modes=['raw','stress','far']
            if (s,k)==('native','S'):
                modes+=['common']
            for mode in modes:
                for f in folds:
                    m=compare(scope(pool,f),s,k,path,mode)
                    key=dict(path=path,scale=s,arm=k,mode=mode,fold=f)
                    out['summary' if f=='all' else 'repeat'].append(dict(**key,**m))
                    out['moments'].append(dict(**key,**{h:m[h] for h in ('n','net','squares','E','se','lo','hi','constant')}))
        layers(pool,path,out)
    risk(pool,out)
    transfer(pool,out)
    main,f=verdict(out,'g')
    second,_=verdict(out,'direct')
    fail=second['own']!=5
    trigger=decide(f,fail)
    out['decision']=[dict(**main,direct_fail=int(fail),trigger=trigger),dict(**second,direct_fail='NA',trigger=second['own'])]
    return out
