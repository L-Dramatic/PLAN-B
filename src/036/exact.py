"""No threshold values. Compare signed separations only."""
from fractions import Fraction as F
from itertools import product
from baseline import bits,scales,paths,sign

def rational(v):
    a,b,c,d=map(F.from_float,v)
    def margins(x,y):
        ordinary=min(a,x)-max(b,y)
        stress=min(a/2,2*a,x/2,2*x)-max(b/2,2*b,y/2,2*y)
        return ordinary,stress
    p,r=margins(c,d)
    m,t=margins(d,c)
    assert not (p>0 and m>0) and r<=p and t<=m
    near=[int(abs(z)<=F(1,100000)) for z in [p,m,c-d,min(map(abs,[a,b,c,d]))]]
    return dict(raw=sign(max(p,0)-max(m,0)),stress=int(r>0)-int(t>0),near=near,
                order=sign(c-d),separation=[p,m,r,t,c-d])

def integers(v):
    ratios=[z.as_integer_ratio() for z in v]
    D=max(b for a,b in ratios)
    A,B,C,Dy=[num*(D//den) for num,den in ratios]
    def test(w,x,y,z):
        return w>x and w>z and y>x and y>z
    ans=[]
    for c,d in [(C,Dy),(Dy,C)]:
        endpoints=[test(A*i,B*j,c*k,d*l) for i,j,k,l in product((1,4),repeat=4)]
        widths=[A-B,A-d,c-B,c-d]
        worst=min(min(A*i-B*j,A*i-d*l,c*k-B*j,c*k-d*l) for i,j,k,l in product((1,4),repeat=4))
        ans.append((int(test(A,B,c,d)),int(all(endpoints)),min(widths),worst))
    p,m=ans
    near=[int(abs(i)*100000<=D) for i in (p[2],m[2],C-Dy,min(abs(t) for t in (A,B,C,Dy)))]
    return dict(raw=p[0]-m[0],stress=p[1]-m[1],near=near,order=(C>Dy)-(Dy>C),
                separation=[F(p[2],D),F(m[2],D),F(p[3],2*D),F(m[3],2*D),F(C-Dy,D)])

def category(x,y):
    return 'pass' if x>0>y else 'ordered_fail' if x>y else 'unordered_fail'

def analyse(pool):
    for q in pool:
        a,b=q['L']
        q['layers']=dict(length='close' if 10*abs(a-b)<=max(a,b) else 'other',
            relative='shorter' if a<b else 'equal' if a==b else 'longer',
            criterion='seen' if q['repeat'] else 'unseen',A=q['data']['A']['state'],fold=str(q['fold']))
        for s in scales:
            x,y=(q['data'][s+k] for k in 'KS')
            l,r=x['types'][1],y['types'][1]
            j=bits(q,s)==(1,0,1,0)
            v=l==r and l in ('a','b')
            t=j and v
            wrong=any(x['codes'][u]==y['codes'][u]==0 for u in [2,3])
            q[s]=dict(U=not(x['S'] or y['S']),J=j,V=v,T=t,wide=j and wrong,side=l if v else 'other')
            for path in paths:
                g,h=x[path],y[path]
                aj,bj=[p[0]>0 and p[1]<0 and not (p[2]>0>p[3]) for p in (g,h)]
                same=min(g[2:]+h[2:])>0 or max(g[2:]+h[2:])<0
                assert j==(aj and bj) and v==same and t==(aj and bj and same)
                assert (not v or q[s]['U']) and (not t or wrong)
                for k,w in zip('KS',(g,h)):
                    row=q['data'][s+k]
                    cats=[category(*w[i:i+2]) for i in (0,2)]
                    alt=[]
                    for i in (0,2):
                        u,d=w[i].as_integer_ratio()
                        z,e=w[i+1].as_integer_ratio()
                        alt.append('pass' if u>0 and z<0 else ('unordered_fail' if u*e<=z*d else 'ordered_fail'))
                    assert cats==alt
                    row[path+'_cats']=cats
                    row[path+'_alt']=alt
                    if t:
                        main=rational(w)
                        audit=integers(w)
                        assert main==audit and (not main['stress'] or main['stress']==main['raw'])
                        row[path+'_result']=main
                        row[path+'_audit']=audit
        q['layers']['side']=q['shared']['side'] if q['shared']['T'] else 'outside'
    for s in scales:
        js={q['key'] for q in pool if bits(q,s)==(1,0,1,0)}
        vs=set()
        for side in ('a','b'):
            vs.update(set.intersection(*[{q['key'] for q in pool if q['data'][s+k]['types'][1]==side} for k in 'KS']))
        assert js & vs=={q['key'] for q in pool if q[s]['T']}

def bounds(u,j,v,t):
    assert 0<=j<=u and 0<=v<=u and max(0,j+v-u)<=t<=min(j,v)

def collections_table(pool,real):
    out=[]
    for s in scales:
        r={k:sum(q[s][k] for q in pool) for k in ('U','J','V','T','wide')}
        u,j,v,t=(r[k] for k in ('U','J','V','T'))
        bounds(u,j,v,t)
        overlap=sum(q['shared']['T'] and q['native']['T'] for q in pool)
        union=sum(q['shared']['T'] or q['native']['T'] for q in pool)
        r.update(common=overlap,union=union,exclusive=t-overlap)
        for k in 'VT':
            for side in 'ab':
                r[k+side]=sum(q[s][k] and q[s]['side']==side for q in pool)
        if real:
            if s=='shared':
                assert (u,j,v,r['Va'],r['Vb'])==(325,171,289,172,117) and 138<=r['wide']<=171
            else:
                assert (u,j,v)==(319,168,283) and 132<=t<=168
        out.append(dict(scale=s,**r))
    return out
