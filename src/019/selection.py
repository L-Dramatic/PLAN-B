"""Fractions are compared by integer cross products."""
from fractions import Fraction as F
from math import comb as C

NA = 'NA'


def balance(m,N,a,c,b,t):
    den = C(N,m)
    return 1-F(C(N-a,m),den)+sum(F(C(c,j)*C(b,m-j)*j,den*(t+j)) for j in range(1,min(c,m)+1))


def select(e,l):
    top = max(e+l,default=None)
    te,tl = e.count(top),l.count(top)
    r = dict(tE=te,tL=tl,large=NA,m=NA,N=NA,a=NA,c=NA,b=NA,t=NA,B_num=NA,B_den=NA)
    if e and l:
        if len(e)==len(l):
            v = F(tl,te+tl)
            r.update(large='equal',m=len(e),N=len(e))
        else:
            x,y = sorted((e,l),key=len)
            h = max(x)
            r.update(large='L' if y is l else 'E',m=len(x),N=len(y),a=sum(s>h for s in y),
                     c=y.count(h),b=sum(s<h for s in y),t=x.count(h))
            p = balance(*(r[k] for k in ('m','N','a','c','b','t')))
            v = p if y is l else 1-p
        r.update(B_num=v.numerator,B_den=v.denominator)
    return r


def compare(x,y):
    return int(x>y)-int(x<y)


def outcome(q,v,pair,values):
    (s,_),(t,_),re,rl,_ = v
    raw = pair['raw']
    e,l = [[values[k][i][0] for i in ids] for k,ids in enumerate(raw)]
    r = dict(qid=q,cell=('E1' if s<=32 else 'E2')+('L1' if t<=968 else 'L2'),
             repeatE=int(re>1),repeatL=int(rl>1),nE=len(e),nL=len(l),**select(e,l),
             conflict=pair['conflict'],reason=pair['reason'],completeE=pair['complete'][0],completeL=pair['complete'][1],
             uniqueE=len(pair['keep'][0]),uniqueL=len(pair['keep'][1]),
             triple=int(bool(pair['triple'])),uncapped=pair['unrestricted'])
    for k,ids in pair['sets'].items():
        for col in ([k] if k!='match' else ['match','float']):
            z = int(col=='float')
            signs = [compare(values[1][j][z],values[0][i][z]) for i,j in ids]
            for f,sign in zip('WDL',(1,0,-1)):
                r[col+f] = signs.count(sign)
            if col=='match':
                exact = signs
            if col=='float':
                r['changed'] = sum(x!=y for x,y in zip(exact,signs))
                r['reversed'] = sum(x*y<0 for x,y in zip(exact,signs))
    passed = [(k,i) for k in range(2) for i in raw[k]]
    for method,z in [('all',None),('top',0),('rawtop',1)]:
        best = max((values[k][i][z] for k,i in passed),default=None) if z is not None else None
        ids = [(k,i) for k,i in passed if z is None or values[k][i][z]==best]
        if z==1:
            r['rawE'] = sum(k==0 for k,i in ids)
            r['rawL'] = len(ids)-r['rawE']
        else:
            for j,key in [(0,'nonEOS'),(1,'cap'),(4,'loop')]:
                r[method+'_'+key] = sum(pair['flags'][k][i][j] for k,i in ids)
    return r
