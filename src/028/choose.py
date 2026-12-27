"""Blind numerical selectors. Inputs are an unlabeled matrix and three scales."""
from decimal import Decimal as D,localcontext
from fractions import Fraction as F
from itertools import permutations

EPS=D('0.0001')
TOL=D('1e-24')
ALL=tuple(range(4))

def scale(xs):
    n=len(xs)
    mu=sum(xs,D(0))/n
    return mu,(sum((x-mu)**2 for x in xs)/(n-1)).sqrt() if n>1 else D(0)

def global_sd(matrices):
    with localcontext() as ctx:
        ctx.prec=72
        return tuple(scale([row[j] for mat in matrices for row in mat])[1]+EPS for j in range(3))

def top(values,tol=0):
    high=max(values.values())
    return tuple(i for i,v in values.items() if high-v<=tol)

def edges(x):
    return [(j,i) for i in ALL for j in ALL if x[j]!=x[i] and all(a>=b for a,b in zip(x[j],x[i]))]

def norm(x,ref,options,eps,den=None):
    pars=[scale([x[i][k] for i in ref]) for k in range(len(x[0]))]
    if den is None:
        den=tuple(sd+eps for mu,sd in pars)
    z={i:sum(((a-pars[j][0])/den[j] if den[j] else D(0)) for j,a in enumerate(x[i])) for i in options}
    win=top(z,TOL)
    return win,dict(den=den,mu=[v[0] for v in pars],z=z,
                    near=any(0<max(z.values())-v<=TOL for v in z.values()))

def main_pair(x,eps=EPS):
    e=edges(x)
    f=tuple(i for i in ALL if not any(b==i for a,b in e))
    a,ad=norm(x,ALL,f,eps)
    w,wd=norm(x,f,f,eps)
    if len(f)==1:
        assert a==w==f
    return f,a,w,ad,wd

def primary(x,fixed,exhaustive=True):
    with localcontext() as ctx:
        ctx.prec=72
        front,a,f,ad,fd=main_pair(x)
        assert norm(x,ALL,ALL,EPS)[0]==a
        assert norm(x,front,front,EPS,ad['den'])[0]==a
        winners={'A':a,'F':f}
        details={'A':ad,'F':fd}
        for name,j in zip(('L','Q','W'),range(3)):
            winners[name]=top({i:x[i][j] for i in ALL})
        winners['raw']=top({i:sum(map(F,x[i])) for i in ALL})
        winners['global'],details['global']=norm(x,ALL,ALL,EPS,fixed)
        rank2={i:sum(2+sum(2*(r[j]>x[i][j])+(r[j]==x[i][j]) for r in x)-1 for j in range(3)) for i in ALL}
        winners['Borda']=top({i:-v for i,v in rank2.items()})
        for label,mat,eps in [('zero',x,D(0)),('LQ',[r[:2] for r in x],EPS)]:
            h,u,v,du,dv=main_pair(mat,eps)
            winners[label+'A'],winners[label+'F']=u,v
            details[label+'A'],details[label+'F']=du,dv
            details[label+'Front']=h
        for i in ALL:
            if i not in front:
                k='omit'+str(i)
                winners[k],details[k]=norm(x,tuple(t for t in ALL if t!=i),front,EPS)
        if exhaustive:
            for perm in permutations(ALL):
                pf,pa,pw,_,_=main_pair([x[i] for i in perm])
                for new,old in [(pf,front),(pa,a),(pw,f)]:
                    assert tuple(sorted(perm[j] for j in new))==old
        return dict(front=front,edges=edges(x),w=winners,detail=details)

# Independent calculation by pairwise differences, with a separate variance identity.
def pair_sd(values):
    n=len(values)
    if n<=1:
        return D(0)
    # Sum_{i<j} (x_i-x_j)^2, accumulated against previous moments.
    squares=total=pair=D(0)
    for i,v in enumerate(values):
        pair+=i*v*v-2*v*total+squares
        total+=v
        squares+=v*v
    return (pair/(n*(n-1))).sqrt()

def backup_sd(matrices):
    with localcontext() as ctx:
        ctx.prec=100
        return tuple(pair_sd(col)+D('1e-4') for col in zip(*(v for mat in matrices for v in mat)))

def other(x,fixed):
    with localcontext() as ctx:
        ctx.prec=100
        points=set(range(len(x)))
        wins={}
        def find(cols):
            bad=set()
            for i in points:
                for j in points-{i}:
                    signs=[x[j][k].compare(x[i][k]) for k in cols]
                    if min(signs)>=0 and max(signs)>0:
                        bad.add(i)
            return points-bad
        def select(cols,eligible,ref,smooth,external=None):
            den=external or [pair_sd([x[t][k] for t in ref])+smooth for k in cols]
            def beats(j,i):
                return sum((x[j][k]-x[i][k])/den[k] for k in cols if den[k])>D('1e-24')
            return tuple(sorted(i for i in eligible if not any(beats(j,i) for j in eligible)))
        tri=range(3)
        front=find(tri)
        for name,cols,offset in [('',tri,D('0.0001')),('zero',tri,0),('LQ',range(2),D('0.0001'))]:
            keep=find(cols)
            wins[name+'A']=select(cols,keep,points,offset)
            wins[name+'F']=select(cols,keep,keep,offset)
        for drop in points-front:
            wins['omit'+str(drop)]=select(tri,front,points-{drop},D('1e-4'))
        wins['global']=select(tri,points,points,0,fixed)
        for k,name in enumerate(['L','Q','W']):
            wins[name]=tuple(i for i in sorted(points) if all(x[i][k]>=r[k] for r in x))
        wins['raw']=tuple(i for i in sorted(points) if all(
            sum(F(x[i][k])-F(r[k]) for k in tri)>=0 for r in x))
        borda=[sum(int(x[i][k].compare(r[k])) for k in tri for r in x) for i in sorted(points)]
        wins['Borda']=tuple(i for i,u in enumerate(borda) if u==max(borda))
        return dict(front=tuple(sorted(front)),w=wins)
