"""Freeze primary dual outputs, then verify and reoptimize diagnostics."""
from fractions import Fraction as F
from collections import defaultdict
from domain import H
from tables import fit,refit,validate
import primal as pr
import prices as du

RHOS = (F(17,40),F(1))


def prices(pair):
    inv = du.balance(pair)
    geo = du.grid(pair)
    rays = {rho:du.ray(pair,rho) for rho in RHOS}
    u = max(p[-1] for p in geo)
    if inv:
        t,x,y,d = max(inv,key=lambda p:p[-1])
        assert d==u
    else:
        x,y,r,s,d = max(geo,key=lambda p:p[-1])
        t = 'NA'
    return inv,geo,rays,(t,x,y,u)


def mix_text(mix):
    return '|'.join(k+'@'+str(w) for k,w in mix)


def solve(pair,scope,base,fee,out):
    inv,geo,rays,(t,x,y,u) = prices(pair)
    out['balance'].extend(dict(scope=scope,t=l,x=a,y=b,D=d) for l,a,b,d in inv)
    out['geometry'].extend(dict(scope=scope,x=a,y=b,R=r,S=s,D=d) for a,b,r,s,d in geo)
    sets = pr.policies(pair)
    code = du.witness(pair,x,y)
    br,bs,g = sets['M'][code]
    r,s,d = du.plane(pair,x,y)
    assert d==u==g-x*br-y*bs-max(r,s)
    if not inv:
        for a,b,_,_,v in geo:
            cr,cs,profit = sets['M'][du.witness(pair,a,b)]
            best = pr.two(sets,cr,cs)[0][3]
            assert v<=profit-best<=u
    # Direct budget check also yields a feasible Mix certificate for every diagnostic.
    (alpha,cr,cs,v,mix),options = pr.two(sets,br,bs)
    assert g-v==u and v==max(r,s)+x*br+y*bs
    for a,b,c,k,m in options:
        out['mix'].append(dict(scope=scope,alpha=a,R=b,S=c,gain=k,chosen=int(a==alpha),
            mixture=mix_text([(tag+'-'+z,f) for tag,z,f in m])))
    out['witness'].append(dict(scope=scope,t=t,x=x,y=y,code=code,R=br,S=bs,first=fee,O=base,
                          M=base+g,Mix=base+v,alpha=alpha,paid_R=cr,paid_S=cs,
                          slack_R=br-cr,slack_S=bs-cs,U_pp=100*u))
    result = dict(scope=scope,U_pp=100*u)
    for rho,label in zip(RHOS,('17','1')):
        ray = rays[rho]
        out['ray'].extend(dict(scope=scope,rho=rho,price=a,R=b,S=c,D=v) for a,b,c,v in ray)
        b,curve = pr.single(sets,rho)
        for B,values in curve.items():
            for k,(rr,ss,gain,weights) in values.items():
                out['curves'].append(dict(scope=scope,rho=rho,budget=B,kind=k,R=rr,S=ss,paid=rr+rho*ss,
                                   accuracy=base+gain,gain=gain,mixture=mix_text(weights),chosen=int(B==b)))
        M,Mix,R,S = [curve[b][k][2] for k in ('M','Mix','R','S')]
        j = M-Mix
        assert 0<=j<=u and j==max(t[-1] for t in ray)
        out['single'].append(dict(scope=scope,rho=rho,budget=b,first=fee,O=base,M=base+M,Mix=base+Mix,
                                  R=base+R,S=base+S,J_pp=100*j,source_pp=100*(Mix-R)))
        result['J'+label+'_pp'] = 100*j
    return result


def gate(all_,clean,low):
    if all_['U_pp']<F(1,2):
        return 'stop'
    if all_['J17_pp']>=F(1,4) and min(clean['J17_pp'],low)>0:
        return 'discuss'
    return 'pause'


def examples(ix,qs,states):
    for scope in ('all','H','A'):
        for row in states:
            if row['scope']!=scope:
                continue
            h,a,i = row['h'],row['action'],row['sid']
            for q,c in qs.items():
                if scope=='all' or c==scope:
                    v = ix[q,h,a,i]
                    yield dict(scope=scope,target=c,qid=q,h=h,action=a,sid=i,
                               gain=F(v['delta'],840*v['D']),harm=F(v['minus'],840*v['D']),
                               fix=F(v['plus'],840*v['D']))


def compute(rows,ws,mode='all',prior=None):
    ix,qs = validate(rows,ws)
    out = defaultdict(list)
    scopes = ['all','H','A','clean',*sorted(qs)]
    for scope in scopes[:1 if mode=='main' else None]:
        pair,base,fee,state = fit(ix,qs,ws,scope)
        assert list(refit(ix,qs,ws,scope))==[t['sid'] for a in 'RS' for t in state if t['action']==a]
        out['states'].extend(state)
        row = solve(pair,scope,base,fee,out)
        out['summary'].append(row)
        if scope=='all' and prior:
            assert dict(out)==prior
    if mode=='main':
        return dict(out)
    main,_,_,clean,*loo = out['summary']
    for row in loo:
        out['leave_one_out'].append(dict(target=qs[row['scope']],**row))
    out['examples'] = list(examples(ix,qs,out['states']))
    for k in ('U_pp','J17_pp','J1_pp'):
        lo,hi = min(loo,key=lambda r:r[k]),max(loo,key=lambda r:r[k])
        out['range'].append(dict(metric=k,low=lo[k],worst=lo['scope'],high=hi[k],best=hi['scope'],
                                 positive=sum(t[k]>0 for t in loo),negative=sum(t[k]<0 for t in loo),
                                 zero=sum(t[k]==0 for t in loo)))
    low = out['range'][1]['low']
    out['decision'] = [dict(**main,clean17=clean['J17_pp'],low17=low,space=int(main['U_pp']>=F(1,2)),
                       price=int(main['J17_pp']>=F(1,4)),safe=int(clean['J17_pp']>0),robust=int(low>0),
                       verdict=gate(main,clean,low))]
    return dict(out)


if __name__=='__main__':
    from ledger import *
    from tables import parse,csv_bytes
    guard('verified')
    rows = parse((P/'ledger.csv').read_text())
    ws = load('policy.bin')[0]
    out = compute(rows,ws,'main')
    dump(P/'main.bin',out)
    seal('main',[P/'main.bin'],'verified')
    guard('main')
    result = compute(rows,ws,prior=load('main.bin'))
    files = []
    for k,v in result.items():
        f = P/(k+'.csv')
        put(f,csv_bytes(v))
        files.append(f)
    seal('sensitivity',files,'main')
