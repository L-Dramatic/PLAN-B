"""Offline independent audit. Needs only the round's public tables and numpy."""
from pathlib import Path
import itertools,hashlib,csv,json,math
import numpy as np

S=['Gemma-2-2B','LFM2.5-1.2B-Base','Qwen2.5-1.5B','SmolLM3-3B-Base']
R=Path('reports/025')
K=[1,2,4,8]

def enumerate_h(c,k):
    choices=list(itertools.combinations(range(8),k))
    return sum(any(i<c for i in z) for z in choices)/len(choices)

E=np.array([[enumerate_h(c,k) for c in range(9)] for k in K])

def recurrence(beta,detail=False):
    # Shift support to zero. Every step uses the ratio of adjacent weights.
    q=np.exp(beta)[:,None]
    t=np.arange(17)
    base=np.maximum(t-8,0)
    u=base.copy()
    w=np.ones((len(beta),17))
    z=w.copy()
    first=w*u
    second=w*u*u
    weights=[w]
    for i in range(8):
        ratio=(8-u)*(t-u)/((u+1)*(9-t+u))
        w=w*q*ratio
        u=u+1
        z+=w
        first+=w*u
        second+=w*u*u
        weights.append(w)
    mean=first/z
    if detail:
        return np.stack(weights,axis=2)/z[:,:,None]
    # With 1..8 total successes only the two extreme cells contribute.
    contrast=np.zeros_like(w)
    for j in range(1,9):
        contrast[:,j]=(weights[j][:,j]-1)/z[:,j]
    return mean,second/z-mean**2,contrast

def solve(hist,total):
    t=np.arange(17)
    n=hist.sum(1)
    minimum=hist@np.clip(t-8,0,8)
    maximum=hist@np.minimum(t,8)
    assert ((minimum<=total)&(total<=maximum)).all()
    active=(total!=minimum)&(total!=maximum)
    edge=np.where(active,0,np.where(minimum==maximum,2,np.where(total==maximum,1,-1)))
    # Safeguarded Newton. Mathematical endpoints require no finite root.
    beta=np.zeros(len(hist))
    left=beta-40
    right=beta+40
    for _ in range(80):
        mu,var,contrast=recurrence(beta)
        error=(mu*hist).sum(1)-total
        needs=active&(abs(error)>n*2e-14)
        if not needs.any():
            break
        left=np.where(error<0,beta,left)
        right=np.where(error>0,beta,right)
        nxt=beta-error/np.maximum(1e-30,(hist*var).sum(1))
        beta=np.where(needs,np.where((nxt>left)&(nxt<right),nxt,(left+right)*.5),beta)
    else:
        raise ArithmeticError('Newton failed')
    for sign in (-1,1):
        contrast[edge==sign,1:9]=sign
    error[~active]=0
    return beta,edge,error/n,(hist*contrast).sum(1)*100/n

def independent_case(a):
    n=len(a)
    X,Y,C=a.reshape(n,4,3).transpose(2,1,0)
    f=np.stack([np.bincount(u+v,minlength=17) for u,v in zip(X,Y)])
    beta,edge,err,B8=solve(f,X.sum(1))
    assert not edge.any()
    p=recurrence(beta,True)
    obs=np.array([[(np.count_nonzero(x)-np.count_nonzero(y))*100/n,
                 sum(int(u)-int(v) for u,v in zip(x,y))*100/(8*n)] for x,y in zip(X,Y)])
    D=B8-obs[:,0]
    sens=[]
    for x,y,b in zip(X,Y,C):
        win,lose=sum(x-b),sum(y-b)
        prob=win/(win+lose) if win+lose else None
        gain=sum((prob**int(u+v)-(1-prob)**int(u+v)) for u,v,h in zip(x,y,b)
                 if h==0 and u+v>0)
        sens.append((prob,100*gain/n))
    pair=np.mean([r[1] for r in sens])-obs[:,0].mean()
    return beta,p,D,sens,pair

def verify_fit(rows,stats,strata,diag,joint):
    beta,p,D,sens,pair=independent_case(rows)
    n=len(rows)
    X,Y,B=rows.reshape(n,4,3).transpose(2,1,0)
    assert len(stats)==5 and len(strata)==68 and len(diag)==35 and len(joint)==324
    for j,s in enumerate(S):
        r=stats[j]
        assert r['student']==s
        x,y=X[j],Y[j]
        check(r['beta'],beta[j])
        check(r['D'],D[j])
        check(r['omit_D'],(sum(D)-D[j])/3)
        check(r['pair_B8'],sens[j][1])
        if sens[j][0] is None:
            assert r['pi']=='NA'
        else:
            check(r['pi'],sens[j][0])
        check(r['D_pair'],sens[j][1]-(sum(x>0)-sum(y>0))*100/n)
        assert int(r['n'])==n
        for tag,v in [('T',x),('R',y)]:
            assert int(r['correct_'+tag])==v.sum() and int(r['covered_'+tag])==np.count_nonzero(v)
        expected=np.zeros(4)
        for t in range(17):
            st=strata[17*j+t]
            mask=x+y==t
            size=mask.sum()
            assert st['student']==s and int(st['t'])==t and int(st['n'])==size
            obs=np.sign(x[mask]).sum()-np.sign(y[mask]).sum()
            assert int(st['observed'])==obs and int(st['x'])==x[mask].sum()
            start=max(0,t-8)
            support=np.arange(start,min(t,8)+1)
            wt=p[j,t,:len(support)]
            check(sum(wt),1)
            effect=(E[:,support]-E[:,t-support])@wt
            expected+=size*effect
            check(st['expected_x'],size*(support@wt))
            check(st['expected'],effect[3]*size)
            check(st['contribution'],100*(effect[3]*size-obs)/n)
        for i,k in enumerate(K):
            for prefix,z in [('T',x),('R',y)]:
                check(r[prefix+str(k)],100*E[i,z].mean())
            check(r['delta'+str(k)],100*(E[i,x]-E[i,y]).mean())
            check(r['B'+str(k)],100*expected[i]/n)
        for u,v in itertools.product(range(9),repeat=2):
            z=joint[81*j+9*u+v]
            assert (z['student'],int(z['x']),int(z['y']),int(z['n']))==(s,u,v,int(((x==u)&(y==v)).sum()))
    check(stats[4]['D'],np.mean(D))
    check(stats[4]['D_pair'],pair)
    for key in stats[4]:
        if key!='student' and stats[4][key]!='NA':
            check(stats[4][key],sum(float(r[key]) for r in stats[:4])/(1 if key.startswith(('correct','covered','n')) else 4))
    for row in diag:
        cells=[(int(z['x']),int(z['y']),int(z['n'])) for z in joint if row['student'] in (z['student'],'pooled')]
        name=row['cell']
        def belongs(x,y):
            return {'neither':x+y==0,'T_only':x>0==y,'R_only':y>0==x,'both':min(x,y)>0,
                    'both_gt':x>y>0,'both_lt':y>x>0,'both_eq':x==y>0}[name]
        parts=[(x,y,w) for x,y,w in cells if belongs(x,y)]
        den=sum(w for x,y,w in cells)
        assert int(row['denom'])==den and sum(w for x,y,w in parts)==int(row['n'])
        sx,sy=sum(x*w for x,y,w in parts),sum(y*w for x,y,w in parts)
        assert (sx,sy,sx-sy)==tuple(int(row[k]) for k in ('x','y','diff'))
        check(row['delta1'],100*(sx-sy)/(8*den))
        check(row['delta8'],100*sum(((x>0)-(y>0))*w for x,y,w in parts)/den)
    return D,pair

def check(a,b,tol=1e-8):
    assert abs(float(a)-float(b))<=tol,(a,b)

def alternative(rows,boot,original=None):
    rng=np.random.Generator(np.random.PCG64(25025))
    n=len(rows)
    result={k:[] for k in ('D','delta1','delta8','B8')}
    maxdiff=maxerr=0.
    assert len(boot)==10000
    features=[]
    for u,v,b in rows.reshape(n,4,3).transpose(1,2,0):
        features.append(np.column_stack([np.eye(17,dtype=np.int64)[u+v],u,v,np.sign(u)-np.sign(v)]))
    for start in range(0,10000,500):
        draws=rng.integers(0,n,size=(500,n),dtype=np.int64)
        if original is not None:
            assert np.array_equal(original[start:start+500],draws)
        weights=np.array([np.bincount(x,minlength=n) for x in draws])
        totals=np.vstack([weights@f for f in features])
        beta,edge,err,ref=solve(totals[:,:17],totals[:,17])
        d8=100*totals[:,19]/n
        data=dict(D=ref-d8,delta1=100*(totals[:,17]-totals[:,18])/(8*n),delta8=d8,B8=ref)
        for key,values in data.items():
            result[key].append(values.reshape(4,-1))
        maxerr=max(maxerr,np.max(abs(err)))
        for i,index in enumerate(draws):
            z=boot[start+i]
            assert int(z['draw'])==start+i+1
            assert z['index_sha256']==hashlib.sha256(index.astype('<i8').tobytes()).hexdigest()
            for j in range(4):
                a=j*500+i
                suffix='_'+str(j)
                assert int(z['edge'+suffix])==edge[a]
                if edge[a]==0:
                    check(z['beta'+suffix],beta[a])
                else:
                    assert z['beta'+suffix]=='NA'
                check(z['residual'+suffix],err[a],1e-10)
    for k,arrays in result.items():
        total=np.hstack(arrays)
        allstats=np.vstack([total,total.mean(0)])
        for suffix,y in zip(['_0','_1','_2','_3',''],allstats):
            diff=np.max(abs(np.array([float(z[k+suffix]) for z in boot])-y))
            assert diff<=1e-8
            maxdiff=max(diff,maxdiff)
        result[k]=allstats
    return result,float(maxdiff),float(maxerr)

def verdict(ds,pair,lo):
    leave=[sum(np.delete(ds,i))/3 for i in range(4)]
    tests=[np.mean(ds)>=.50,lo>0,np.count_nonzero(ds>0)>=3 and all(z>0 for z in leave) and pair>0]
    return next((i for i,v in enumerate(tests,2) if not v),5)

def verify(rows,tables,indices=None):
    ds,pair=verify_fit(rows,tables['summary'],tables['strata'],tables['diagnostics'],tables['joint'])
    stats,diff,err=alternative(rows,tables['bootstrap'],indices)
    for row in tables['intervals']:
        j=(S+['macro']).index(row['student'])
        q=np.partition(stats[row['metric']][j],[249,9749])
        check(row['lower'],q[249])
        check(row['upper'],q[9749])
    lo,hi=np.sort(stats['D'][-1])[[249,9749]]
    d,=tables['decision']
    check(d['D'],ds.mean())
    check(d['D_pair'],pair)
    check(d['lower'],lo)
    check(d['upper'],hi)
    check(d['min_leave'],(sum(ds)-max(ds))/3)
    assert int(d['positives'])==np.count_nonzero(ds>0)
    assert int(d['stage'])==verdict(ds,pair,lo)
    return dict(stage=int(d['stage']),D=float(ds.mean()),lower=float(lo),upper=float(hi),
                D_pair=float(pair),max_draw_difference=diff,max_balance_error=err)

def main():
    files=json.loads((R/'manifest.json').read_bytes())
    tables={}
    for f,meta in files.items():
        assert Path(f).name==f and f.endswith('.csv')
        path=R/f
        assert hashlib.sha256(path.read_bytes()).hexdigest()==meta['sha256']
        with path.open(encoding='utf8',newline='') as source:
            tables[path.stem]=list(csv.DictReader(source))
        assert len(tables[path.stem])==meta['rows']
    rows=[]
    for z in tables['paired_counts']:
        *q,count=map(int,z.values())
        assert len(q)==12 and 0<count<=1319 and (not rows or q>rows[-1])
        assert all(0<=b<=min(x,y) and x+y-b<=8 for x,y,b in np.reshape(q,(4,3)))
        rows.extend([q]*count)
    assert len(rows)==1319
    for j,s in enumerate(S):
        for k,m in enumerate('TR'):
            cols=[int(z['correct']) for z in tables['repeat'] if z['student']==s and z['group']==m]
            assert len(cols)==8 and sum(cols)==sum(r[3*j+k] for r in rows)
    print('Public rebuild OK',len(rows),verify(np.array(rows),tables))

if __name__=='__main__':
    main()
