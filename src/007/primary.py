"""Main read of frozen ordered ballots. No sampling or reassignment of groups."""
from fractions import Fraction as Q
from store import check
from rook import decide


def bounds(n,g,h,a,b,w,k):
    if not n or not w:
        return (Q(int(bool(n))),)*2
    u,v = w-b,a
    z = min(v,max(u,w//2))
    s = n*(g+h)+6*g*h
    def f(x):
        y = n*w+6*x
        return Q(1) if s>y else Q(1,k+1) if s==y else Q(0)
    return f(z*(w-z)),f(min(u*(w-u),v*(w-v)))


def public_bounds(ref):
    def v(k):
        return 0 if ref[k]=='NA' else int(ref[k])
    return bounds(*map(v,'G_n P_cg R_cg P_wrong R_wrong L_wrong L_wtie'.split()))


def classify(a,b,g):
    if not a or not b:
        return 'empty'
    if len(a)>1 or len(b)>1:
        return 'both' if len(a)>1 and len(b)>1 else 'break' if len(a)>1 else 'enter'
    if a==b:
        return 'keep'
    return 'gain' if g in b else 'loss' if g in a else 'wrong'


def score(top,g):
    r = {}
    for k,t in top.items():
        v = Q(int(g in t),len(t) or 1)
        r.update({k+'_top':len(t),k+'_in':int(g in t),k+'_F':int(t[:1]==[g]),
                  k+'_num':v.numerator,k+'_den':v.denominator})
    for pair in ['LE','EZ','ZC','LC']:
        a,b = (top[x] for x in pair)
        r[pair+'_set'] = int(set(a)!=set(b))
        r[pair+'_flip'] = int(a[:1]!=b[:1])
        r[pair+'_kind'] = classify(a,b,g)
    return r


def evaluate(item,ref,g):
    check(all(str(v)==ref[k] for k,v in item['row'].items()) and len(ref)==6+len(item['row']),'006 visible')
    low,high = public_bounds(ref)
    s = item['scores']
    labels = list(s['L'])
    p,r = [[s[k].get(x,0) for x in labels] for k in 'PR']
    d = []
    for x,l in s['L'].items():
        count,rem = divmod(s['C'][x]-l,6)
        check(not rem,'C integer')
        d.append(count)
    n,m = sum(p),sum(d)
    check(n==int(ref['G_n'])==sum(r)>0 and m==int(ref['agree']),'n m')
    h,num,scores,tops = decide(p,r,d)
    top = {k:[labels[i] for i in ids] for k,ids in tops.items()}
    for k in 'LC':
        check(list(zip(labels,scores[k]))==list(s[k].items()) and item['tops'][k]==top[k],'006 L C')
    common = set(item['tops']['P'])&set(item['tops']['R'])
    check(bool(common)==(max(scores['L'])==max(p)+max(r)),'common equality')
    if common:
        check(common==set(top['L'])==set(top['E'])==set(item['tops']['X']),'common sets')
    top['I'] = item['tops']['I']
    # All choices finalized before using correctness.
    row = score(top,g)
    if g in labels:
        check(d[labels.index(g)]==int(ref['dg']),'dg')
    else:
        check(int(ref['dg'])==0,'absent')
    for k in 'ILC':
        check(str(Q(row[k+'_num'],row[k+'_den']))==ref[k+'_U'] and
              row[k+'_F']==int(ref[k+'_F']),'006 U/F')
    check(low<=Q(row['E_num'],row['E_den'])<=high,'E bound')
    row.update(n=n,m=m,candidates=len(p),L_tie=int(len(top['L'])>1),common=int(bool(common)),
               same=int(bool(common) and len(item['tops']['P'])==len(item['tops']['R'])==1),
               small=int(len(p)<=2),lo=str(low),hi=str(high))
    return dict(labels=labels,p=p,r=r,d=d,H=h,N=num,scores=scores,tops=tops,row=row)
