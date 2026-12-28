"""Integer-denominator path. No classification or aggregation calls to the primary path."""
from fractions import Fraction as Q
from itertools import product
from math import sqrt

def reconstruct(scores):
    fractions=[float.fromhex(v).as_integer_ratio() for v in scores]
    unit=max(x[1] for x in fractions)
    assert all(unit%y==0 for x,y in fractions)
    v=[x*(unit//y) for x,y in fractions]
    d=[v[j]-v[j+1] for j in range(0,8,2)]
    X=d[::2]
    Y=d[1::2]
    exists=all(x>y for x,y in product(X,Y))
    exact=all(x>0 for x in X) and all(y<0 for y in Y)
    within=[x>y for x,y in zip(X,Y)]
    if exact:
        kind='H'
    elif exists:
        kind='W'
    elif all(within):
        kind='X'
    else:
        kind='F'
    # Multiply every endpoint by 2 before the integer comparison.
    scaled_x=[x*a for x in X for a in [1,4]]
    scaled_y=[y*b for y in Y for b in [1,4]]
    safe=all(i>j for i,j in product(scaled_x,scaled_y))
    distances=d+[min(X)-max(Y),X[0]-Y[0],X[1]-Y[1]]
    return dict(state=kind,d=[Q(x,unit) for x in d],J=exists,
                L=Q(max(Y),unit),U=Q(min(X),unit),robust=kind=='W' and safe,
                scaled_U=Q(min(scaled_x),2*unit),scaled_L=Q(max(scaled_y),2*unit),
                near=any(100000*abs(z)<=unit for z in distances),
                signs=[0 if z==0 else 1 if z>0 else -1 for z in d],internal=within)

def audit(groups,data):
    rows=sum(groups,[])
    n=len(rows)
    g=len(groups)
    pairs=[(q['R']['state'],q['P']['state']) for q in rows]
    for i,key in enumerate('RP'):
        expected=data['states'][i]
        assert expected['N']==n and expected['condition']==key
        for s in 'HWXF':
            assert sum(pair[i]==s for pair in pairs)==expected[s]
        assert expected['J']==sum(q[key]['J'] for q in rows)
        num=sum(q[key]['robust'] for q in rows)
        assert num==expected['robust_W'] and Q(num,n)==expected['robust_all']
        assert (Q(num,expected['W']) if expected['W'] else 'NA')==expected['within_W']
        assert expected['near']==sum(q[key]['near'] for q in rows)
    for row in data['transition']:
        for code in 'HWXF':
            assert pairs.count((row['R'],code))==row[code]
    errors=[]
    totals={}
    lower={}
    for row in data['summary']:
        s=row['metric']
        accept='HW' if s=='J' else s
        hist=[0]*5
        for i in range(0,n,2):
            a,b=pairs[i]
            c,d=pairs[i+1]
            value=int(a in accept)+int(c in accept)-int(b in accept)-int(d in accept)
            hist[value+2]+=1
        assert hist==[row[k] for k in ['m2','m1','z','p1','p2']]
        assert sum(hist)==g==row['groups']
        first=sum(Q(x*(k-2),2) for k,x in enumerate(hist))
        second=sum(Q(x*(k-2)**2,4) for k,x in enumerate(hist))
        assert first==row['sum_v'] and second==row['sum_v2']
        mu=100*first/g
        assert mu==row['delta']
        se=sqrt(sum(c*(50*(k-2)-mu)**2 for k,c in enumerate(hist))/(g*(g-1)))
        lo,hi=float(mu)-se*1.96,float(mu)+se*1.96
        errors.extend((abs(se-row['se']),abs(lo-row['low']),abs(hi-row['high'])))
        totals[s]=mu
        lower[s]=lo
    assert max(errors)<=1e-8 and totals['W']==totals['J']-totals['H']
    reversals=[]
    for j,report in enumerate(data['direction']):
        d=[q['R']['d'][2*j:2*j+2] for q in rows]
        tx=sum(not x for x,y in d)
        ty=sum(not y for x,y in d)
        ax=Q(2*sum(x>0 for x,y in d)+tx,2*n)
        ay=Q(2*sum(y<0 for x,y in d)+ty,2*n)
        reverse={i for i,(x,y) in enumerate(d) if x<0<y}
        reversals.append(reverse)
        assert report==dict(view='KS'[j],N=n,x=ax,y=ay,equal=(ax+ay)/2,strict=sum(y<0<x for x,y in d),
            reverse=len(reverse),both_a=sum(min(z)>0 for z in d),both_b=sum(max(z)<0 for z in d),
            tie_x=tx,tie_y=ty,either_tie=sum(0 in z for z in d))
    for r in data['lengths']:
        indices=[]
        for i,q in enumerate(rows):
            a,b=q['lengths']
            label='longer' if a>b else 'shorter' if a<b else 'same'
            if label==r['layer'] or r['layer']=='close' and min(a,b)*10>=max(a,b)*9:
                indices.append(i)
        assert len(indices)==r['N']
        for k in 'RP':
            for s in 'HWXF':
                assert sum(rows[i][k]['state']==s for i in indices)==r[k+s]
        assert (Q(100*(r['RW']-r['PW']),len(indices)) if indices else 'NA')==r['delta']
    rd=Q(100*sum(int(q['R']['robust'])-int(q['P']['robust']) for q in rows),n)
    criteria=[totals['W']>=10,lower['W']>0,totals['J']>0,rd>0]
    first=next((j for ok,j in zip(criteria,(2,2,3,3)) if not ok),4)
    assert data['decision']==[dict(execution_ok=1,W10=int(criteria[0]),low_positive=int(criteria[1]),
        J_positive=int(criteria[2]),robust_positive=int(criteria[3]),robust_delta=rd,
        reverse_both=len(set.intersection(*reversals)),reverse_any=len(set.union(*reversals)),first=first)]
    return max(errors)
