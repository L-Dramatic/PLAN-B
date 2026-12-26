"""Aggregate only locked evaluation comparisons. Four students stay together."""
from common import *
from fractions import Fraction as F
from statistics import median
import numpy as np

BASELINES='RELSGNM'
RULES='P'+BASELINES+'UQ'

def select(rows,mode):
    return [q for q in rows if mode=='plus' or (q['both'] and q['cell']!=mode and not (mode=='distinct' and q['same']))]

def expected(q,k,e,l):
    if not q['both']:
        return l if e==NA else e
    return e+(l-e)*q[k]

def hit(q,k,student,field='hit'):
    r=q['details'][student]
    return expected(q,k,r['E'+field],r['L'+field])

def loss(q,k,student):
    r=q['details'][student]
    if not q['both']:
        return r['Eloss'] if r['Lloss']==NA else r['Lloss']
    p=float(q[k])
    return math.fsum([(1-p)*r['Eloss'],p*r['Lloss']])

def avg(v):
    return F(sum(v),len(v)) if v else NA

def rates(data,field):
    return {k:100*avg([hit(q,k,j,field) for q in data for j in range(4)]) for k in RULES}

def compare(data,scope,field='hit'):
    keys=['P','R','D','F','best','DF','DQ','DM','PMdifferent',*RULES[2:]]
    if not data:
        return dict(scope=scope,n=0,**dict.fromkeys(keys,NA))
    v=rates(data,field)
    best=max(v[k] for k in BASELINES)
    return dict(scope=scope,n=len(data),P=v['P'],R=v['R'],D=v['P']-v['R'],
        F=''.join(k for k in BASELINES if v[k]==best),best=best,DF=v['P']-best,
        DQ=v['P']-v['Q'],DM=v['P']-v['M'],PMdifferent=sum(q['P']!=q['M'] and not q['same'] for q in data),
        **{k:v[k] for k in RULES[2:]})

def bounds(data,scope):
    shared=[]
    separate=[]
    base=[]
    for q in data:
        e=[hit(q,'E',j) for j in range(4)]
        l=[hit(q,'L',j) for j in range(4)]
        top=max(sum(e),sum(l))
        assert all(sum(hit(q,k,j) for j in range(4))<=top for k in RULES)
        shared.append(top)
        separate.append(sum(map(max,e,l)))
        base.append(sum(hit(q,'R',j) for j in range(4)))
    b,c,i=[25*avg(v) for v in [base,shared,separate]]
    return dict(scope=scope,n=len(data),R=b,shared=c,individual=i,shared_gain=c-b,individual_gain=i-b,unreachable=100-i)

def per_student(data,scope):
    for j,name in enumerate(STUDENTS):
        losses={k:sorted(loss(q,k,j) for q in data) for k in RULES}
        n=len(data)
        mean={k:math.fsum(v)/n for k,v in losses.items()}
        a,b=mean['R'],mean['P']
        rel=(a-b)/a if a else (0 if not b else NA)
        for k in RULES:
            v=losses[k]
            yield dict(scope=scope,student=name,rule=k,n=n,
                hit=100*avg([hit(q,k,j) for q in data]),strict=100*avg([hit(q,k,j,'strict') for q in data]),
                exact=100*avg([hit(q,k,j,'exact') for q in data]),near=100*avg([hit(q,k,j,'near') for q in data]),
                J=mean[k],median=median(v),P90=v[(9*n-1)//10],P99=v[(99*n-1)//100],
                P_R=b-a,relative=rel)

def moves(data,scope):
    for j,name in enumerate([*STUDENTS,'mean']):
        for label,direction in [('all',None),('EL',1),('LE',-1),('stay',0)]:
            pool=[q for q in data if direction is None or q['P']-q['R']==direction]
            events=[(hit(q,'P',s),hit(q,'R',s)) for q in pool for s in (range(4) if j==4 else [j])]
            fix,bad,yes,no=[events.count(v) for v in [(1,0),(0,1),(1,1),(0,0)]]
            scale=F(100,len(data)*(4 if j==4 else 1))
            yield dict(scope=scope,student=name,direction=label,questions=len(pool),fix=fix,harm=bad,
                 both=yes,neither=no,fix_pp=scale*fix,harm_pp=scale*bad,net_pp=scale*(fix-bad))

def diagnostics(data):
    for c in ['all',*CELLS]:
        for b in range(1,5):
            pool=[q for q in data if (q['bin']==b if c=='all' else q['cell']==c and q['local']==b)]
            for j,name in enumerate(STUDENTS):
                d=[q['details'][j]['diff'] for q in pool]
                r=dict(cell=c,bin=b,student=name,n=len(d),median=median(d) if d else NA,
                    late=50*avg([2 if x>.005 else 0 if x<-.005 else 1 for x in d]) if d else NA)
                for k in 'PR':
                    r['hit'+k]=100*avg([hit(q,k,j) for q in pool]) if d else NA
                    r['J'+k]=math.fsum(loss(q,k,j) for q in pool)/len(d) if d else NA
                yield r

def boot(data):
    x=sorted(data,key=lambda q:q['qid'])
    n=len(x)
    count=np.array([[sum(hit(q,k,j) for j in range(4)) for k in 'PRELSGNM'] for q in x],dtype=np.int64)
    rng=np.random.Generator(np.random.PCG64(SEED))
    sums=np.empty((10000,3),dtype=np.int64)
    for i in range(len(sums)):
        ix=rng.integers(0,n,size=n,dtype=np.int64)
        a=count[ix].sum(axis=0)
        sums[i]=[a[0]-a[1],a[0]-max(a[1:]),a[0]-a[-1]]
    ranked=np.sort(sums,axis=0)
    return [dict(draw=i+1,PR=int(a),PF=int(b),PM=int(c)) for i,(a,b,c) in enumerate(sums)],{
        key+tail:F(int(ranked[idx,j])*25,n) for j,key in enumerate(['PR','PF','PM']) for idx,tail in [(249,'low'),(9749,'high')]}

def judge(dual,plus,ci,cap,students,drops):
    npos=sum(h>0 for h,a,b in students)
    safe=sum(b<=a for h,a,b in students)
    # Use exact binary64 operands for a rational comparison to 110%.
    protect=all(10*F(b)<=11*F(a) for h,a,b in students)
    stable=all(r['n'] and r['D']>0 for r in drops)
    flags=dict(room=cap>=F(3,10),gain=dual['D']>=3,lower=ci['PRlow']>0,overall=plus['D']>=F(3,10),
               breadth=npos>=3,loss=safe>=3,protect=protect,stable=stable,baseline=dual['DF']>=2,quota=dual['DQ']>0)
    order=[['room'],['gain','lower','overall','breadth'],['loss','protect','stable'],['baseline','quota']]
    stage=next((i for i,v in enumerate(order,3) if not all(flags[k] for k in v)),7)
    return dict(stage=stage,positive=npos,nonworse=safe,**{k:int(v) for k,v in flags.items()},**ci)

def compute(rows):
    dual=select(rows,'dual')
    summary=[compare(dual,'dual'),compare(rows,'plus')]
    assert summary[0]['D']*len(dual)==summary[1]['D']*len(rows)
    sensitivity=[compare(select(rows,c),'omit_'+c) for c in CELLS]+[compare(select(rows,'distinct'),'distinct')]
    for scope,data in [('dual',dual),('plus',rows)]:
        sensitivity.extend(compare(data,scope+'_'+f,f) for f in ['near','exact','strict'])
    limits=[bounds(dual,'dual'),bounds(rows,'plus')]
    students=list(per_student(dual,'dual'))+list(per_student(rows,'plus'))
    j={(r['student'],r['rule']):r for r in students if r['scope']=='dual'}
    sp=[(j[s,'P']['hit']-j[s,'R']['hit'],j[s,'R']['J'],j[s,'P']['J']) for s in STUDENTS]
    samples,ci=boot(dual)
    decision=judge(*summary,ci,limits[1]['shared_gain'],sp,sensitivity[:4])
    examples=[]
    for label,v in [('fix',1),('harm',-1)]:
        chosen=[]
        for q in dual:
            diff=[hit(q,'P',j)-hit(q,'R',j) for j in range(4)]
            if diff.count(v):
                chosen.append(dict(kind=label,qid=q['qid'],count=diff.count(v),fix=diff.count(1),harm=diff.count(-1)))
        examples.extend(sorted(chosen,key=lambda r:(-r['count'],r['qid']))[:5] or
                    [dict(kind=label,qid=NA,count=0,fix=0,harm=0)])
    return dict(summary=summary,bounds=limits,students=students,changes=list(moves(dual,'dual'))+list(moves(rows,'plus')),
        sensitivity=sensitivity,diagnostics=list(diagnostics(dual)),decision=[decision],examples=examples,bootstrap=samples)
