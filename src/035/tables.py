"""OOF and guard reports. Each head makes its own hard decisions."""
from common import *
from metrics import *
import audit

def cross(out,scale,kind,values,axis):
    freq=Counter(values)
    assert sum(freq.values())==sum(freq[i,j] for i,j in product(axis,repeat=2))
    for i,j in product(axis,repeat=2):
        out.append(dict(scale=scale,kind=kind,row=i,column=j,n=freq[i,j]))

def counts(s,k,f,rows):
    out=dict(scale=s,arm=k,fold=f,n=len(rows))
    for j,view in enumerate('KS'):
        for name in LABELS:
            out[view+'_'+name]=sum(q['types'][j]==name for q in rows)
        for i,slot in enumerate('xy'):
            c=[q['codes'][2*j+i] for q in rows]
            for h,key in enumerate(['wrong','tie','correct']):
                out[view+slot+'_'+key]=c.count(h)
    out.update(H=sum(q['H'] for q in rows),mean=sum(q['mean'] for q in rows)/len(rows))
    return out

def report(data,other,guard,backup,m):
    A=('original','A')
    rows=data[A]
    assert Counter(x['state'] for x in rows)==dict(zip(STATES,[408,281,45,290]))
    transitions=[]
    checks=[]
    summaries=[]
    moments=[]
    summary={}
    comps={}
    independent={}
    freq=[]
    details=[]
    types=[]
    groups=[]
    shifts={}
    keep={}
    alt_harms=[]
    for scale in SCALES:
        K,S=(scale,'K'),(scale,'S')
        a,b=data[K],data[S]
        shifts[scale]=[(y['K']-x['K'],y['S']-x['S']) for x,y in zip(a,b)]
        for j,view in enumerate('KS'):
            cross(types,scale,view,[(x['types'][j],y['types'][j]) for x,y in zip(a,b)],LABELS)
        cross(checks,scale,'K_by_S',shifts[scale],[-1,0,1])
        for label in (K,S):
            cross(transitions,scale,label[1],[(x['state'],y['state']) for x,y in zip(rows,data[label])],STATES)
        for f,idx in [(j,r['eval']) for j,r in enumerate(m['routes'])]+[('all',list(range(1024)))]:
            for key in [K,S]+([A] if scale=='shared' else []):
                details.append(counts(*key,f,[data[key][i] for i in idx]))
            bins=Counter((other[K][i]['K'],other[K][i]['S'],other[S][i]['K'],other[S][i]['S']) for i in reversed(idx))
            rebuilt,stats,rect,hm=audit.reconstruct(bins)
            if f!='all':
                for bits in product((0,1),repeat=4):
                    freq.append(dict(scale=scale,fold=f,**dict(zip(('KK','KS','SK','SS'),bits)),n=bins[bits]))
            block=[(a[i]['K'],a[i]['S'],b[i]['K'],b[i]['S']) for i in idx]
            result,measures=four(block)
            result.update({k:measures['delta'][k] for k in ('se','lo','hi')})
            audit.compare(result,rebuilt)
            assert rect==Counter(shifts[scale][i] for i in idx)
            for key,value in measures.items():
                audit.compare(value,stats[key])
                moments.append(dict(scale=scale,fold=f,metric=key,**value))
            rec=dict(scale=scale,fold=f,**result)
            if f=='all':
                summary[scale]=rec
                keep[scale]=rebuilt
                assert sum(x['delta'] for x in summaries if x['scale']==scale)/4==rec['delta']
            else:
                summaries.append(rec)
            for pair,left,right in [('SK',S,K),('SA',S,A),('KA',K,A)]:
                for key in ['K','S','H','mean','IF']:
                    if key=='IF' and f!='all':
                        continue
                    def gather(d,g,t):
                        return g[t] if key=='IF' else [d[t][i][key] for i in idx]
                    test=audit.check_pair(*(gather(other,backup,t) for t in (left,right)))
                    value=paired(*(gather(data,guard,t) for t in (left,right)))
                    audit.compare(value,test)
                    if pair=='SK' and key=='H':
                        audit.compare(value,hm)
                    record=dict(scale=scale,fold=f,pair=pair,metric=key,**value)
                    groups.append(record)
                    if f=='all':
                        comps[scale,pair,key]=record
                        independent[scale,pair,key]=test
                        if scale=='shared' and ((pair=='SK' and key in ['H','K','IF']) or (pair=='SA' and key=='IF')):
                            alt_harms.append(test['pp'])
    cross(checks,'both','shared_by_native',[(x[1],y[1]) for x,y in zip(shifts['shared'],shifts['native'])],[-1,0,1])
    bystate=[]
    K,S=('shared','K'),('shared','S')
    for label in STATES:
        ids=[i for i,q in enumerate(rows) if q['state']==label]
        for key in ['S','H']:
            x,y=[[data[tag][i][key] for i in ids] for tag in (S,K)]
            value=paired(x,y)
            audit.compare(value,audit.check_pair(*[[other[tag][i][key] for i in ids] for tag in (S,K)]))
            bystate.append(dict(base=label,metric=key,both=sum(a*b for a,b in zip(x,y)),
                neither=sum(not(a or b) for a,b in zip(x,y)),**value))
    for key in ('S','H'):
        for field in ['n','left','right','up','down','total','squares']:
            assert sum(x[field] for x in bystate if x['metric']==key)==comps['shared','SK',key][field]
    with (P/'cases.jsonl').open('x') as out:
        for j,key in enumerate(m['keys']):
            out.write(json.dumps(dict(key=key,A=rows[j]['state'],shared=shifts['shared'][j],
                native=shifts['native'][j],Ktrain=data[K][j]['state'],Strain=data[S][j]['state']))+'\n')
    decision=test_result(summary,summaries,comps)
    wins=sum(x['scale']=='shared' and x['only_S']>x['only_K'] for x in summaries)
    assert decision['trigger']==audit.decision(keep['shared']['delta'],keep['shared']['lo'],wins,keep['native']['delta'],alt_harms)
    for scale in SCALES:
        for alias,pair,key in [('K','SK','K'),('H','SK','H'),('IF','SK','IF'),('IF_A','SA','IF')]:
            check=independent[scale,pair,key]
            assert decision[scale+'_'+alias+'_alarm']==(check['pp']< -2)
            assert decision[scale+'_'+alias+'_risk']==(check['lo']< -2)
    for name,values in [('summary',list(summary.values())),('repeat',summaries),('paired',groups),('moments',moments),
            ('frequency',freq),('counts',details),('transitions',transitions),('diagnostics',bystate),('cross',checks),
            ('patterns',types),('decision',[decision])]:
        csvout(P/(name+'.csv'),values)
    print(decision)
