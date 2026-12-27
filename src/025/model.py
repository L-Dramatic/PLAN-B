"""Main implementation: integer pass numerators, conditional log weights, bisection."""
import numpy as np
from math import comb,log
from collections import Counter
from source import ST,sha

K=(1,2,4,8)
U=np.arange(9)
T=np.arange(17)
V=T[:,None]-U
valid=(V>=0)&(V<=8)
W=np.array([[log(comb(8,u)*comb(8,t-u)) if 0<=t-u<=8 else -np.inf for u in range(9)] for t in range(17)])
H=np.array([[1-comb(8-c,k)/comb(8,k) for k in K] for c in range(9)])
DIFF=H[U]-H[V.clip(0,8)]
LO=np.maximum(0,T-8)
HI=np.minimum(8,T)

def probabilities(beta):
    z=W+np.asarray(beta).reshape(-1,1,1)*U
    p=np.exp(z-z.max(2,keepdims=True))
    return p/p.sum(2,keepdims=True)

def fit(freq,target,details=False):
    n=freq.sum(1)
    lower,upper=freq@LO,freq@HI
    assert (n>0).all() and ((lower<=target)&(target<=upper)).all()
    edge=np.select([lower==upper,target==lower,target==upper],[2,-1,1],0)
    a,b=np.full(len(n),-40.),np.full(len(n),40.)
    for _ in range(56):
        mid=(a+b)/2
        below=((probabilities(mid)@U)*freq).sum(1)<target
        a,b=np.where(below,mid,a),np.where(below,b,mid)
    beta=(a+b)/2
    p=probabilities(beta)
    p[edge==-1]=np.eye(9)[LO]
    p[edge==1]=np.eye(9)[HI]
    p[edge==2]=probabilities([0])[0]
    residual=((p@U*freq).sum(1)-target)/n
    assert (abs(residual)<=1e-10).all()
    if details:
        return beta,edge,residual,p
    return beta,edge,residual,100*((p*DIFF[None,:,:,3]).sum(2)*freq).sum(1)/n

def paired(x,y,b):
    d=x+y-2*b
    if not d.sum():
        return 'NA',0.
    pi=(x-b).sum()/d.sum()
    return pi,100*np.where((b==0)&(d>0),pi**d-(1-pi)**d,0).mean()

def counts(x,y):
    out=np.zeros((len(x),17),dtype=np.int64)
    np.add.at(out,(np.arange(len(x))[:,None],x+y),1)
    return out

def full(a):
    n=len(a)
    x,y,b=a.reshape(n,4,3).T
    freq=counts(x,y)
    beta,edge,err,p=fit(freq,x.sum(1),True)
    assert not edge.any(),'degenerate full sample'
    ref=np.einsum('stu,tuk->stk',p,DIFF)
    B=100*(ref*freq[:,:,None]).sum(1)/n
    X,Y=100*H[x].mean(1),100*H[y].mean(1)
    delta=X-Y
    delta[:,0]=100*(x-y).sum(1)/(8*n)
    delta[:,3]=100*((x>0).sum(1)-(y>0).sum(1))/n
    assert np.max(abs(delta[:,0]-B[:,0]))<1e-8
    D=B[:,3]-delta[:,3]
    summary,joint,diag,strata=[],[],[],[]
    for j,s in enumerate(ST):
        u,v=x[j],y[j]
        pi,pair=paired(u,v,b[j])
        out=dict(student=s,n=n,correct_T=u.sum(),correct_R=v.sum(),covered_T=(u>0).sum(),covered_R=(v>0).sum())
        for i,k in enumerate(K):
            for name,z in zip(('T','R','delta','B'),(X,Y,delta,B)):
                out[name+str(k)]=z[j,i]
        out.update(beta=beta[j],residual=err[j],D=D[j],pi=pi,pair_B8=pair,D_pair=pair-delta[j,3],
                   omit_D=np.delete(D,j).mean())
        summary.append(out)
        cells=Counter(zip(u,v))
        for r in range(9):
            for c in range(9):
                joint.append(dict(student=s,x=r,y=c,n=cells[r,c]))
        for t in T:
            mask=u+v==t
            size=mask.sum()
            observed=((u[mask]>0).sum()-(v[mask]>0).sum())
            expected=size*ref[j,t,3]
            strata.append(dict(student=s,t=t,n=size,x=u[mask].sum(),expected_x=size*(p[j,t]@U),
                    residual_x=size*(p[j,t]@U)-u[mask].sum(),observed=observed,expected=expected,
                    mean_observed=observed/size if size else 'NA',mean_expected=ref[j,t,3],
                    contribution=100*(expected-observed)/n,macro_contribution=25*(expected-observed)/n))
    sums={'n','correct_T','correct_R','covered_T','covered_R'}
    summary.append({k:('macro' if k=='student' else 'NA' if k in ('pi','beta','omit_D','residual') else
                    sum(r[k] for r in summary)/(1 if k in sums else 4)) for k in summary[0]})
    for s,u,v in zip(ST+['pooled'],[*x,x.flatten()],[*y,y.flatten()]):
        both=(u>0)&(v>0)
        groups={'T_only':(u>0)&(v==0),'R_only':(u==0)&(v>0),'both':both,'neither':(u==0)&(v==0),
                'both_gt':both&(u>v),'both_eq':both&(u==v),'both_lt':both&(u<v)}
        assert sum(q.sum() for q in list(groups.values())[:4])==len(u)
        assert groups['T_only'].sum()-groups['R_only'].sum()==(u>0).sum()-(v>0).sum()
        for name,q in groups.items():
            diff=(u[q]-v[q]).sum()
            diag.append(dict(student=s,cell=name,n=q.sum(),denom=len(u),x=u[q].sum(),y=v[q].sum(),
                       diff=diff,delta1=100*diff/(8*len(u)),delta8=100*((u[q]>0).sum()-(v[q]>0).sum())/len(u)))
    return dict(summary=summary,joint=joint,diagnostics=diag,strata=strata)

def draw_rows(a,idx):
    x,y,_=a[idx].reshape(len(idx),len(a),4,3).transpose(2,0,1,3).reshape(-1,len(a),3).transpose(2,0,1)
    beta,edge,err,B=fit(counts(x,y),x.sum(1))
    fields=dict(delta1=100*(x-y).mean(1)/8,delta8=100*((x>0).mean(1)-(y>0).mean(1)),B8=B)
    fields['D']=B-fields['delta8']
    result={}
    for key,val in dict(**fields,beta=beta,edge=edge,residual=err).items():
        z=val.reshape(4,-1)
        for j in range(4):
            result[key+str('_'+str(j))]=z[j]
        if key in fields:
            result[key]=z.mean(0)
    return result

def samples(a):
    idx=np.random.Generator(np.random.PCG64(25025)).integers(0,len(a),size=(10000,len(a)),dtype=np.int64)
    rows=[]
    for start in range(0,len(idx),250):
        sub=idx[start:start+250]
        stats=draw_rows(a,sub)
        for i,r in enumerate(sub):
            item=dict(draw=start+i+1,index_sha256=sha(r.astype('<i8').tobytes()))
            item.update({k:v[i] for k,v in stats.items()})
            for j in range(4):
                if item['edge_'+str(j)]:
                    item['beta_'+str(j)]='NA'
            rows.append(item)
    return rows,idx

def stage(D,low,ds,leave,pair):
    if D<0.5:
        return 2
    if low<=0:
        return 3
    if sum(x>0 for x in ds)<3 or min(leave)<=0 or pair<=0:
        return 4
    return 5

def decide(summary,boot):
    results=[]
    for suffix,r in zip(['_0','_1','_2','_3',''],summary):
        for k in ('delta1','delta8','B8','D'):
            z=sorted(item[k+suffix] for item in boot)
            results.append(dict(student=r['student'],metric=k,value=r[k],lower=z[249],upper=z[9749]))
    D,low,pair=summary[-1]['D'],results[-1]['lower'],summary[-1]['D_pair']
    ds=[s['D'] for s in summary[:-1]]
    leave=[s['omit_D'] for s in summary[:-1]]
    assert min(map(abs,[D-.5,low,pair,*ds,*leave]))>1e-8,'precision review required'
    return results,[dict(execution='verified',D=D,minimum=.5,lower=low,upper=results[-1]['upper'],
                         positives=sum(int(x>0) for x in ds),min_leave=min(leave),D_pair=pair,
                         stage=stage(D,low,ds,leave,pair))]
