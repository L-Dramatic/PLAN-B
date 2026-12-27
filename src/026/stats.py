"""Per-question products, integer numerators and question-weighted diagnostics."""
from base import *
from fractions import Fraction as F
from collections import Counter,defaultdict

def arms(ranked,rnd,states):
    t=[[side[0]] for side in ranked]
    same=[[r for r in side if r.step==side[0].step] for side in ranked]
    best=[next((r for r in side if states[r[:2]]=='F'),None) for side in ranked]
    fixed=[[r] for r in best] if all(best) else t
    return dict(T=t,U=ranked,R42=[[r] for r in rnd],S=same,TU=[t[0],ranked[1]],
                UT=[ranked[0],t[1]],fix=fixed),all(best)

def grid(pair,status):
    pos,neg=[Counter(status[r[:2]] for r in side) for side in pair]
    out={a+b:pos[a]*neg[b] for a in STATES for b in STATES}
    denom=len(pair[0])*len(pair[1])
    assert sum(out.values())==denom>0
    return out|dict(den=denom,event=out['FZ']+out['ZF'])

def start(pair,p,lens):
    counts=[]
    for side in pair:
        counts.append(Counter('answer' if a else 'eos' if e else 'none'
               for a,e in [start_loss(p,lens[r[:2]]) for r in side]))
    a,b=counts
    m,n=map(len,pair)
    x,y=a['answer'],b['answer']
    return dict(either=x*(n-y)+(m-x)*y,pos_only=x*(n-y),neg_only=(m-x)*y,both=x*y,
                neither=(m-x)*(n-y),pos_eos=a['eos']*n,neg_eos=b['eos']*m,
                pos_loss=x*n,neg_loss=y*m,den=m*n)

def prob(x,key='event'):
    return F(x[key],x['den'])

def fracsum(seq):
    return sum(seq,F(0))

def qtiles(hist):
    data=sorted(hist.items())
    mass=fracsum(hist.values())
    running=F(0)
    result={}
    for x,w in data:
        running+=w
        for k in (25,50,75,90,95,99):
            if k not in result and 100*running>=k*mass:
                result[k]=x
    assert running==mass and mass>0
    return dict(mean=float(fracsum(x*w for x,w in data)/mass),
                **{'p'+str(k):result[k] for k in result})

def calculate(mixed,ranked,choices,prompts,lengths,real=True):
    records=[]
    details=defaultdict(Counter)
    private=[]
    keys=sorted(mixed,key=str.encode)
    for num,q in enumerate(keys):
        p=min(768,prompts[q])
        assert p>0
        sides=ranked[q]
        st={r[:2]:cut(p,lengths[r[:2]],2048) for side in sides for r in side}
        large={r[:2]:cut(p,lengths[r[:2]],4096) for side in sides for r in side}
        groups,eligible=arms(sides,choices['R42'][q],st)
        counts={a:grid(pair,st) for a,pair in groups.items()}
        counts.update({a+'4096':grid(groups[a],large) for a in ('T','U')})
        startcells={a:start(pair,p,lengths) for a,pair in groups.items()}
        diff=prob(counts['T'])-prob(counts['U'])
        assert counts['fix']['event']<=counts['T']['event']
        item=dict(q=num,key=q,praw=prompts[q],p=p,pools=list(map(len,sides)),grid=counts,keep_start=startcells,
                  delta_num=diff.numerator,delta_den=diff.denominator,eligible=eligible,
                  stepsizes=list(map(len,groups['S'])),ties=[],repair=[],choices={})
        for arm,pair in groups.items():
            item['choices'][arm]=[[r[:2] for r in side] for side in pair]
            for label,side in zip(['pos','neg'],pair):
                for r in side:
                    c=lengths[r[:2]]
                    details[arm,label,'answer_tokens'][c]+=F(1,len(side))
                    details[arm,label,'lost_answer_tokens'][start_loss(p,c)[0]]+=F(1,len(side))
        for j,(label,side) in enumerate(zip(('pos','neg'),sides)):
            best=groups['fix'][j][0]
            x=side[0]
            item['ties'].append(sum(r.score==x.score for r in side))
            change=dict(rank_drop=side.index(best),score_change=best.score-x.score,
                        length_change=lengths[best[:2]]-lengths[x[:2]])
            item['repair'].append(change)
            for key,v in change.items():
                details['fix',label,key][v]+=1
                if best!=x:
                    details['changed',label,key][v]+=1
            for rank,r in enumerate(side,1):
                private.append(dict(q=num,side=label,step=r.step,line=r.line,uid=r.uid,score=r.score,
                  rank=rank,c=lengths[r[:2]],s2048=st[r[:2]],s4096=large[r[:2]],
                  lost=start_loss(p,lengths[r[:2]])[0],eos_only=start_loss(p,lengths[r[:2]])[1],
                  T=int(rank==1),R42=int(r==choices['R42'][q][j]),repair=int(r==best)))
        records.append(item)
    if real:
        csvwrite(P/'rows.csv',private)
        with (P/'questions.jsonl').open('x',encoding='utf8') as fp:
            for z in records:
                print(json.dumps(z,ensure_ascii=False,allow_nan=False,separators=(',',':')),file=fp)
    return records,details

def aggregate(records,details):
    n=len(records)
    def total(arm,cell,group='grid'):
        return fracsum(prob(z[group][arm],cell) for z in records)
    summary=[]
    for arm in records[0]['grid']:
        cells={k:total(arm,k) for k in CELLS}
        assert sum(cells.values())==n
        events=cells['FZ']+cells['ZF']
        summary.append(dict(arm=arm,den=n,**{k:float(v) for k,v in cells.items()},event=float(events),H=float(events*100/n)))
    diagnostics=[]
    def add(group,arm,metric,value,unit='questions'):
        diagnostics.append(dict(group=group,arm=arm,metric=metric,value=float(value) if value is not None else 'NA',unit=unit))
    ht,hu,tu,ut=[total(arm,'event')*100/n for arm in ['T','U','TU','UT']]
    contributions=[(tu-hu+ht-ut)/2,(ut-hu+ht-tu)/2]
    assert sum(contributions)==ht-hu
    for j,side in enumerate(['pos','neg']):
        add('contribution',side,'shapley',contributions[j],'pp')
        for arm,field in [('S','stepsizes'),('U','pools')]:
            count=sum(z[field][j]==1 for z in records)
            add('single',arm,side,count)
            add('single_pct',arm,side,100*count/n,'pct')
        add('ties','T',side,sum(z['ties'][j]>1 for z in records))
        add('repair','fix',side+'_changed',sum(z['repair'][j]['rank_drop']>0 for z in records))
    add('prompt','all','over768',sum(z['praw']>768 for z in records))
    add('prompt','all','over768_pct',100*sum(z['praw']>768 for z in records)/n,'pct')
    for arm in records[0]['keep_start']:
        for cell in records[0]['keep_start'][arm]:
            if cell!='den':
                add('keep_start',arm,cell,100*total(arm,cell,'keep_start')/n,'pct')
    for key,hist in details.items():
        arm,side,metric=key
        if arm!='changed':
            assert fracsum(hist.values())==n
        for stat,v in qtiles(hist).items():
            add(metric,arm,side+'_'+stat,v,'score' if metric=='score_change' else 'ranks' if metric=='rank_drop' else 'tokens')
    for category,cell in [('all','event'),('FZ','FZ'),('ZF','ZF')]:
        diffs=[prob(z['grid']['T'],cell)-prob(z['grid']['U'],cell) for z in records]
        for sign,name in [(1,'positive'),(0,'zero'),(-1,'negative')]:
            vs=[v for v in diffs if (v>0)-(v<0)==sign]
            add('delta_n',category,name,len(vs))
            add('delta_contribution',category,name,100*fracsum(vs)/n,'pp')
    for arm in ['T','U','S','R42','fix']:
        add('partial',arm,'either_side',sum(total(arm,k) for k in CELLS if 'P' in k))
    add('repair','fix','eligible',sum(z['eligible'] for z in records))
    add('repair','fix','eligible_pct',100*sum(z['eligible'] for z in records)/n,'pct')
    add('repair','T','drop_non_FF',n-total('T','FF'))
    add('repair','fix','removed',total('T','event')-total('fix','event'))
    add('repair','fix','removed_pct',100*(1-total('fix','event')/total('T','event')) if ht else None,'pct')
    return summary,diagnostics

def bootstrap(records,save=True):
    n=len(records)
    rng=np.random.Generator(np.random.PCG64(26026))
    vals=np.array([z['delta_num']/z['delta_den'] for z in records])
    results=[]
    hashes=[]
    for i in range(10000):
        idx=rng.integers(0,n,size=n,dtype=np.int64)
        results.append(float(100*vals[idx].mean()))
        hashes.append(sha(idx.astype('<i8',copy=False).tobytes()))
    if save:
        csvwrite(P/'bootstrap.csv',(dict(draw=i+1,delta=v,index_sha256=hashes[i]) for i,v in enumerate(results)))
    ordered=sorted(results)
    return ordered[249],ordered[9749],results,hashes

def decision(summary,lo,hi):
    h={s['arm']:s['H'] for s in summary}
    counts={s['arm']:s['event'] for s in summary}
    ht=h['T']
    diff=ht-h['U']
    removed=(counts['T']-counts['fix'])/counts['T'] if counts['T'] else None
    return dict(n=summary[0]['den'],H_T=ht,H_U=h['U'],delta=diff,lower=lo,upper=hi,H_S=h['S'],
            T_minus_S=ht-h['S'],H_T4096=h['T4096'],H_U4096=h['U4096'],removed_fraction=removed if removed!=None else 'NA',
            stage=stage(ht,diff,lo,h['S'],h['T4096'],removed))
