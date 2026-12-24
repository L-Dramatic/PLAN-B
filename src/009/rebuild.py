"""Recompute all derived tables from the public pilot and outcome shards alone."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from store import *
from primary import plan,schedule,deletion,STATES

BASIC = ('8','14','32','ASC','ESC')
METHODS = BASIC+tuple('SDMER')
CMP = ('S','M','E','R','14')
KINDS = ('same_right','same_wrong','fix','harm','wrong_switch')


def parse(root):
    rows = []
    pilot = []
    for f in range(5):
        for b in range(4):
            name = f'f{f}-b{b}.csv'
            before,after = [records(root/k/name) for k in ['pilot','repeat']]
            check(len(before)==len(after)==2000,'shard')
            for p,y in zip(before,after):
                check(key(p)==key(y) and int(p['fold'])==f and int(p['seed'])//25==b,'join')
                r = {k:(v if k in ['qid','side','kind'] or k.endswith('net') else int(v)) for k,v in y.items()}
                r['h'] = p['h']
                check(r['h'] in STATES and r['kind'] in KINDS,'codes')
                for k in BASIC:
                    check(0<r['n'+k]<=32 and r['y'+k] in (0,1) and r['t'+k]>=0,'baseline')
                check(r['n8']==8 and r['n14']==14 and r['n32']==32 and
                      r['t8']<=r['t14']<=r['t32'] and r['S32']==1,'endpoints')
                for k in 'SDg':
                    z = 'y' if k=='g' else k
                    a,c = r[z+'8'],r[z+'32']
                    check(a in (0,1) and c in (0,1) and c-a==r['d'+k] and
                          r[k+'reward8']==2*a-1 and r[k+'reward32']==2*c-1 and
                          F(r[k+'net'])==2*(c-a)-F(9,50),'rewards')
                check((r['dS'],r['y8'],r['y32'])==dict(fix=(1,0,1),harm=(1,1,0),wrong_switch=(1,0,0),
                      same_right=(0,1,1),same_wrong=(0,0,0))[r['kind']],'kind')
                rows.append(r)
                pilot.append(p)
    ids = [sorted({r['qid'] for r in rows if r['fold']==f}) for f in range(5)]
    check(len(set().union(*map(set,ids)))==200 and all(len(q)==40 for q in ids),'split')
    expected = [(f,k,x,q) for f in range(5) for k in range(100) for x in 'AB' for q in ids[f]]
    check(expected==[(r['fold'],r['seed'],r['side'],r['qid']) for r in rows],'keys')
    for j in range(0,len(rows),80):
        check(all(a['D32']==b['D32'] for a,b in zip(rows[j:j+40],rows[j+40:j+80])),'pair')
    return rows,pilot


def metrics(rs):
    totals = {z+k:sum(r[z+k] for r in rs) for k in METHODS for z in 'ynt'}
    totals.update(n=len(rs),delta=F(100*(totals['yD']-totals['yS']),len(rs)))
    totals['delta_pp'] = float(totals['delta'])
    for k in CMP:
        totals['D_minus_'+k] = F(100*(totals['yD']-totals['y'+k]),len(rs))
        totals['tokens_minus_'+k] = totals['tD']-totals['t'+k]
    return totals


def describe(rs):
    z = dict(rows=len(rs))
    for k in 'SDg':
        h = Counter(r['d'+k] for r in rs)
        total = h[1]-h[-1]
        z.update({k+'_mean':F(total,len(rs)),k+'_pos':h[1],k+'_neg':h[-1],k+'_zero':h[0],k+'_total':total})
    types = Counter(r['kind'] for r in rs)
    z.update({k:types[k] for k in KINDS})
    z.update(S_bias=z['S_mean']-z['g_mean'],D_bias=z['D_mean']-z['g_mean'],
             harm_excess=2*z['harm'],switch_excess=z['wrong_switch'])
    check(z['harm_excess']+z['switch_excess']==z['S_total']-z['g_total'],'decomposition')
    return z


def movement(rs):
    diffs = [r['pD']-r['pS'] for r in rs]
    amount = sum(max(x,0) for x in diffs)
    change = sum(r['yD']-r['yS'] for r in rs)
    check(sum(diffs)==0 and amount==sum(map(abs,diffs))/2 and
          change==sum(d*r['dg'] for r,d in zip(rs,diffs)),'movement')
    fields = dict(r=amount,equal=diffs.count(0),net=change)
    for k in ('fix','harm','wrong_switch','same_right','same_wrong'):
        for label,sign in [('in',1),('out',-1)]:
            subset = [(r,d) for r,d in zip(rs,diffs) if r['kind']==k and d*sign>0]
            fields[k+'_'+label+'_n'] = len(subset)
            fields[k+'_'+label+'_mass'] = sum(abs(d) for r,d in subset)
            fields[k+'_'+label+'_gain'] = sum(d*r['dg'] for r,d in subset)
    check(sum(v for k,v in fields.items() if k.endswith('_gain'))==change,'by kind')
    return fields


def decision(out,overall):
    loo = out['leave_one_out']
    folds = out['folds']
    pos = lambda kind:sum(x['delta']>0 for x in folds if x['group']==kind)
    ds = [r['delta'] for r in loo]
    tests = dict(threshold=overall['delta']>=F(1,2),folds=pos('fold')>=4,sides=pos('side')==2,
                 deletions=all(x>0 for x in ds),price=100*overall['tD']<=102*overall['tS'])
    for k in CMP[1:]:
        tests['beats_'+k] = overall['yD']>overall['y'+k]
    return dict(delta=overall['delta'],delta_pp=overall['delta_pp'],direction=(overall['delta']>0)-(overall['delta']<0),
                positive_folds=pos('fold'),positive_sides=pos('side'),loo_pos=sum(x>0 for x in ds),
                loo_zero=ds.count(0),loo_neg=sum(x<0 for x in ds),minimum=min(ds),maximum=max(ds),
                D_over_S=F(overall['tD'],overall['tS']),**tests,passed=all(tests.values()),
                failures='|'.join(k for k,v in tests.items() if not v) or 'none')


def leave(rows,ids,plans):
    for q,raw in deletion(rows,ids,plans):
        counts = Counter()
        j = 0
        for row in rows:
            if row['qid']==q:
                continue
            if row['dg']:
                counts[raw[j+2],raw[j+3]] += row['dg']
                counts[raw[j],raw[j+1]] -= row['dg']
            j += 4
        check(j==len(raw),'exclusion')
        total = sum(F(num*n,den) for (num,den),n in counts.items())
        yield dict(excluded=q,questions=199,rows=39800,net=total,delta=F(total,398),delta_pp=float(F(total,398)))


def build(root):
    rows,pilots = parse(root)
    out = defaultdict(list)
    qs,plans = plan(rows)
    for f,t in enumerate(plans[None]):
        for h,info in t.items():
            out['train_states'].append(dict(fold=f,h=h,**info))
        check(sum(v['rows'] for v in t.values())==32000,'training')
    choices = schedule(rows,plans[None])
    for r,p,c in zip(rows,pilots,choices):
        check(all(p[k]==str(v) for k,v in c.items()),'public choices')
        r.update(c)
        for k in 'SDMER':
            w = r['p'+k]
            check(0<=w<=1,'probability')
            r['y'+k] = r['y8']+w*r['dg']
            r['t'+k] = r['t8']+w*(r['t32']-r['t8'])
            r['n'+k] = 8+24*w
    examples = {}
    for r in rows:
        diff = r['pD']-r['pS']
        tag = (r['kind'],(diff>0)-(diff<0))
        if tag not in examples:
            examples[tag] = dict(**key(r),kind=r['kind'],h=r['h'],pS=r['pS'],pD=r['pD'],
                                 gain=diff*r['dg'],token_diff=r['tD']-r['tS'])
    out['examples'] = list(examples.values())
    for i in range(0,len(rows),40):
        rs = rows[i:i+40]
        a = rs[0]
        d = metrics(rs)
        check(all(d['n'+k]==560 for k in (*'SDMER','14')),'560')
        b = dict(fold=a['fold'],seed=a['seed'],side=a['side'],**d,**movement(rs))
        for k in 'SDME':
            b['tie'+k],b['take'+k] = a['tie'+k],a['take'+k]
            b['edge'+k] = next(r[k] for r in rs if r['edge'+k])
        out['batches'].append(b)
    overall = metrics(rows)
    for label,func in [('all',lambda r:'all'),('fold',lambda r:r['fold']),('side',lambda r:r['side']),
                       ('block',lambda r:r['seed']//25),('qid',lambda r:r['qid']),('state',lambda r:r['h'])]:
        groups = defaultdict(list)
        for r in rows:
            groups[func(r)].append(r)
        for value,rs in sorted(groups.items()):
            out['diagnostics'].append(dict(group=label,value=value,**describe(rs)))
            if label=='qid':
                check(len(rs)==200,'question coverage')
                out['question_pairs'].append(dict(qid=value,fold=rs[0]['fold'],**metrics(rs)))
            elif label not in ('all','state'):
                out['folds'].append(dict(group=label,value=value,**metrics(rs)))
            if label in ('all','side'):
                for k in METHODS:
                    n,t,y = (sum(r[z+k] for r in rs) for z in 'nty')
                    out['baselines'].append(dict(side=value,method=k,questions=200,rows=len(rs),correct=y,
                        accuracy=F(y,len(rs)),pct=float(F(100*y,len(rs))),samples=n,avg_samples=F(n,len(rs)),
                        tokens=t,avg_tokens=F(t,len(rs))))
    pairs = out['question_pairs']
    check(sum(x['delta'] for x in pairs)/200==overall['delta'],'equal question')
    for sign in (-1,1):
        selected = sorted((x for x in pairs if sign*x['delta']>0),key=lambda x:(-sign*x['delta'],x['qid']))
        mass = sum(x['delta'] for x in selected)
        for rank,x in enumerate(selected[:5],1):
            out['contributors'].append(dict(sign=sign,rank=rank,qid=x['qid'],delta=x['delta'],
                contribution=x['delta']/200,same_sign_share=F(x['delta'],mass),
                net_share=F(x['delta'],200*overall['delta']) if overall['delta'] else 'NA'))
    if not out['contributors']:
        out['contributors'] = [dict(sign=0,rank=0,qid='NA',delta=0,contribution=0,same_sign_share='NA',net_share='NA')]
    out['summary'].append(dict(**overall,**movement(rows),zero_batches=sum(r['r']==0 for r in out['batches']),
        mean_r=sum(x['r'] for x in out['batches'])/1000,unsupported=sum(x['fallback'] for x in choices),
        **{'D_over_'+k:F(overall['tD'],overall['t'+k]) for k in CMP}))
    print('Rebuilding deletions',flush=True)
    out['leave_one_out'] = list(leave(rows,qs,plans))
    out['decision'] = [decision(out,overall)]
    return out


if __name__=='__main__':
    assert __debug__
    out = build(R)
    for k,v in out.items():
        check(encoded(v)==(R/(k+'.csv')).read_bytes(),'public table',k)
    print('Public match',len(out),out['decision'])
