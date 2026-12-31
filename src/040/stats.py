"""Exact binary margins. Orthogonal contrast verification on a common integer lattice."""
from common import *
from collections import Counter
from fractions import Fraction as F
import math,struct,itertools,statistics
METRICS='Z Ze U V G W unstable'.split()
PAIR='Z U G'.split()
GRID=list(itertools.product((-1,0,1),repeat=4))
def number(h):
    v=float.fromhex(h)
    assert math.isfinite(v) and struct.unpack('f',struct.pack('f',v))[0]==v
    return v

def measure(g,e,alt=False):
    a,b,d,l=g
    if not alt:
        m=min(a,l)-max(b,d)
        mr=min(b,d)-max(a,l)
        c,h,p,t=[sum(x*y for x,y in zip(g,r))/4 for r in [(1,1,1,1),(1,1,-1,-1),(1,-1,1,-1),(1,-1,-1,1)]]
        pos,neg=m>0,mr>0
        w=a>b and l>d
        u=min(a,l)>0>max(b,d)
        v=max(a,l)<0<min(b,d)
        weak=min(a,-b,-d,l)
        order=[sign(a-b),sign(l-d)]
    else:
        c=((a+l)+(b+d))/4
        t=((a+l)-(b+d))/4
        h=((a-l)+(b-d))/4
        p=((a-l)-(b-d))/4
        cap=max(abs(h),abs(p))
        m,mr=2*(t-cap),2*(-t-cap)
        pos,neg=t>cap,-t>cap
        w=t>abs(p)
        weak=min(c+t-abs(h+p),t-c-abs(h-p))
        u=weak>0
        v=min(-c-t-abs(h+p),c-t-abs(h-p))>0
        order=[sign(t+p),sign(t-p)]
    assert [c+h+p+t,c+h-p-t,c-h+p-t,c-h-p+t]==list(g)
    assert sum(x*x for x in g)==4*(c*c+h*h+p*p+t*t)
    assert u<=pos<=w and v<=neg and not(pos and neg)
    z=pos-neg
    dominance=dict(t=t,nt=-t,h=h,nh=-h,p=p,np=-p)
    winners=[k for k,val in dominance.items() if val==max(dominance.values())]
    return dict(g=g,c=c,h=h,p=p,t=t,m=m,mr=mr,weak=weak,epsilon=e,
        Z=z,Ze=int(m>4*e)-int(mr>4*e),U=int(u),V=int(v),G=int(pos)-u,W=int(w),unstable=int(w)-pos,
        robust=int(pos and weak>2*e),order=order,signs=list(map(sign,g)),top=winners[0] if len(winners)==1 else 'tie')

def evaluate(v,alt):
    assert len(v)==8
    if alt:
        ratios=[x.as_integer_ratio() for x in v]
        scale=max(y for x,y in ratios)
        a=[x*(scale//y) for x,y in ratios]
        return measure([F(u-w,scale) for u,w in zip(a[::2],a[1::2])],F(scale+max(map(abs,a)),scale*10000),True)
    r=list(map(F.from_float,v))
    return measure([r[i]-r[i+1] for i in range(0,8,2)],(1+max(map(abs,r)))/10000)

def interval(n,s,q,alt=False):
    row=dict(n=n,total=s,squares=q,D=None,SE=None,low=None,high=None,lower_positive=None,constant=None)
    if not n:
        return row
    D=F(100*s,n)
    row.update(D=float(D))
    if n>1:
        var=F(10000*(n*q-s*s),n*n*(n-1))
        se=math.sqrt(float(var)) if not alt else 100*math.sqrt(float((q-F(s*s,n))/(n*(n-1))))
        lo=float(D)-1.96*se
        hi=float(D)+1.96*se
        ok=D>0 and D*D>F(49,25)**2*var
        assert ok==(s>0 and 625*(n-1)*s*s>2401*(n*q-s*s))
        row.update(SE=se,low=lo,high=hi,lower_positive=int(ok),constant=int(var==0))
    return row
def estimate(v,alt=False):
    if alt:
        c=Counter(v)
        return interval(sum(c.values()),sum(x*c[x] for x in c),sum(x*x*c[x] for x in c),True)
    return interval(len(v),sum(v),sum(x*x for x in v))
def passed(r,nets):
    return int(100*r['total']>=10*r['n'] and r['lower_positive'] and sum(x>0 for x in nets)>=3)
def first(k,ke,s,se,blocked=False):
    return 1 if blocked else 2 if not(k and ke) else 3 if not s else 4 if not se else 5

def decision(summary,blocked=False):
    by={(r['material'],r['metric'],r['fold']):r for r in summary}
    flags={}
    for mat in 'KS':
        for metric in ('Z','Ze'):
            flags[mat+metric]=passed(by[mat,metric,'all'],[by[mat,metric,i]['total'] for i in range(4)])
    n=by['S','G','all']['total']
    return dict(blocked=int(blocked),**flags,G=n,G52=int(n>=52),first=first(*flags.values(),blocked=blocked))
def counts(v):
    c=Counter(v)
    return [c[1],c[0],c[-1]]
def repeat(s,base):
    r=dict(**base,n=len(s))
    for var,vals in [('Z',[a['Z'] for a in s]),('Ze',[a['Ze'] for a in s]),
            ('xy',[a['order'][0] for a in s]),('yx',[a['order'][1] for a in s])]:
        for suffix,n in zip(['pos','tie','neg'],counts(vals)):
            r[var+'_'+suffix]=n
    for k in ['W','unstable','U','V','G','robust']:
        r[k]=sum(a[k] for a in s)
    r.update(drop_pos=r['Z_pos']-r['Ze_pos'],drop_neg=r['Z_neg']-r['Ze_neg'],
             G_rate=r['G']/len(s),G_given_pos=r['G']/r['Z_pos'] if r['Z_pos'] else 'NA')
    g=[a['signs'] for a in s]
    for i,target in enumerate([1,-1,-1,1]):
        r[f'correct{i+1}']=sum(a[i]==target for a in g)
        r[f'tie{i+1}']=sum(a[i]==0 for a in g)
    for name,i,j in [('xy',0,1),('yx',3,2)]:
        r[name+'_both']=sum(a[i]>0>a[j] for a in g)
        r[name+'_reverse']=sum(a[i]<0<a[j] for a in g)
    r.update(always_a=g.count([1]*4),always_b=g.count([-1]*4))
    assert r['U']==g.count([1,-1,-1,1]) and r['V']==g.count([-1,1,1,-1])
    return r

def tables(items,alt):
    out={k:[] for k in ('summary','repeat','moments','components','signs','joint','paired')}
    for f in [0,1,2,3,'all']:
        rows=[x for x in items if f=='all' or x['fold']==f]
        assert len(rows)==(512 if f=='all' else 128)
        for m in 'SK':
            b=dict(fold=f,material=m)
            v=[x[m] for x in rows]
            for k in METRICS:
                out['summary'].append(dict(**b,metric=k,**estimate([a[k] for a in v],alt)))
            out['repeat'].append(repeat(v,b))
            for k in ('c','h','p','t','m','weak'):
                a=[x[k] for x in v]
                n=len(a)
                s=sum(a)
                q=sum(x*x for x in a)
                if alt:
                    d=max(x.denominator for x in a)
                    ints=sorted(int(x*d) for x in a)
                    assert s==F(sum(ints),d) and q==F(sum(x*x for x in ints),d*d)
                    assert statistics.median(a)==F(sum(ints[n//2-1:n//2+1]),2*d)
                out['moments'].append(dict(**b,metric=k,n=n,total=s,squares=q,mean=s/n,
                    mean_absolute=sum(map(abs,a))/n,median=statistics.median(a)))
            c=Counter(x['top'] for x in v)
            out['components'].append(dict(**b,**{k:c[k] for k in ('t','nt','h','nh','p','np','tie')}))
            counts4=Counter(tuple(x['signs']) for x in v)
            for z in GRID:
                out['signs'].append(dict(**b,g1=z[0],g2=z[1],g3=z[2],g4=z[3],n=counts4[z]))
            freq=Counter((x['Z'],x['Ze'],x['W'],x['U'],x['V'],*x['order']) for x in v)
            for z,n in sorted(freq.items()):
                out['joint'].append(dict(**b,Z=z[0],Ze=z[1],W=z[2],U=z[3],V=z[4],xy=z[5],yx=z[6],n=n))
        for k in PAIR:
            diff=[x['S'][k]-x['K'][k] for x in rows]
            out['summary'].append(dict(fold=f,material='S-K',metric=k,**estimate(diff,alt)))
            c=Counter((x['S'][k],x['K'][k]) for x in rows)
            for i,j in itertools.product((-1,0,1) if k=='Z' else (0,1),repeat=2):
                out['paired'].append(dict(fold=f,metric=k,S=i,K=j,n=c[i,j]))
    out['decision']=[decision(out['summary'])]
    return out
def restore(v,o,inv,alt):
    check_route(o,inv,len(v))
    if alt:
        return [v[j] for j in inv]
    result=[None]*len(v)
    for j,i in enumerate(o):
        result[i]=v[j]
    return result

def run():
    verify('formal')
    verify('select40')
    route=read(P/'route.json')
    scores=lines(P/'main.scores')
    check=lines(P/'main.reverse')
    assert len(scores)==8192 and len(check)==32
    assert all(scores[31-j][k]==r[k] for j,r in enumerate(check) for k in ('input_hash','vec_sha','logit','last'))
    allrows=[]
    for alt in [False,True]:
        records=restore(scores,route['order'],route['inverse'],alt)
        assert [x['input_hash'] for x in records]==route['hashes']
        rows=[]
        for i,q in enumerate(route['samples']):
            v=[number(a['logit']) for a in records[i*16:i*16+16]]
            rows.append(dict(key=q['key'],fold=q['fold'],canonical=q['canonical'],S=evaluate(v[:8],alt),K=evaluate(v[8:],alt)))
        allrows.append(rows)
    assert allrows[0]==allrows[1]
    a,b=[tables(rows,bool(i)) for i,rows in enumerate(allrows)]
    for name,tab in a.items():
        for x,y in zip(tab,b[name],strict=True):
            for k,u in x.items():
                assert u==y[k] or (k in ('SE','low','high') and abs(u-y[k])<=1e-8)
        csvout(P/(name+'.csv'),tab)
    write(P/'results.json',allrows)
    write(P/'second.json',b)
    examples={}
    for q in sorted(allrows[0],key=lambda r:r['key'].encode()):
        for m in 'SK':
            x=q[m]
            key=str((m,x['Z'],x['U'],x['W']))
            if len(examples.setdefault(key,[]))<5:
                examples[key].append(q['key'])
    write(P/'examples.json',examples)
    seal('main',['results.json','second.json','examples.json','formal.lock','select40.lock']+[k+'.csv' for k in a])
    print(a['decision'])
