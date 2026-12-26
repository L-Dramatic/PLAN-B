"""Integer edge contributions. No model or private inputs."""
from common import *
from fractions import Fraction as F
import numpy as np
from collections import Counter

def edge(row,k,dead=5000,noend=False):
    d=int(row[k+('dn' if noend else 'd')])
    z=sign(d) if abs(d)>dead else 0
    r=int(row[k+('N' if noend else 'R')])
    short=int(row[k+'S'])
    actions=dict(R=r,S=short,G=-short,U=0)
    actions.update(dict(first=-1,last=1) if k=='W' else dict(E=-1,L=1))
    return d,z,actions

def fourths(r):
    def h(k):
        _,z,a=edge(r,k)
        return z*a['R']
    return 2*h('W')-h('X1')-h('X2')

def measure(rows,scope,dead=5000,noend=False):
    summary=dict(scope=scope,n=len(rows))
    diag=[]
    for name,labels in [('W',['W']),('X',['X1','X2'])]:
        count=Counter()
        n=len(rows)*len(labels)
        for row in rows:
            for k in labels:
                d,z,actions=edge(row,k,dead,noend)
                r=actions['R']
                count['explicit']+=int(z!=0)
                count['joint'+str(r+1)+str(z+1)]+=1
                count['teacher_second']+=1+r
                count['student_second']+=1+z
                count['teacher_ties']+=int(r==0)
                count['student_ties']+=int(z==0)
                for a,x in actions.items():
                    count[a]+=1+x*z
                    count['loss_'+a]+=abs(d)-x*d
                    count['tie_'+a]+=int(x==0)
                if name=='X':
                    move=(r-1)*z
                    count['plus']+=max(move,0)
                    count['minus']+=max(-move,0)
                    count['better']+=int(move>0)
                    count['worse']+=int(move<0)
                    count['changed']+=int(r!=1)
        v={a:F(50*count[a],n) for a in actions}
        base='SGU' if name=='W' else 'SGUEL'
        best=max(v[a] for a in base)
        prefix=name+'_'
        for a in actions:
            summary[prefix+a]=v[a]
        summary['B_'+name]=best
        summary['best_'+name]=''.join(a for a in base if v[a]==best)
        summary['G_'+name]=v['R']-best
        summary['clear_'+name]=F(100*count['explicit'],n)
        summary['common_'+name]=v['R']-max(v[a] for a in 'SGU')
        t=dict(scope=scope,kind=name,questions=len(rows),edges=n)
        for a in ['R','S','G','U','first','last','E','L']:
            t['loss_'+a]=F(count['loss_'+a],2000000*n) if a in actions else NA
            t['tie_'+a]=count['tie_'+a] if a in actions else NA
        for i in range(3):
            for j in range(3):
                t[f'joint{i}{j}']=count[f'joint{i}{j}']
        for a in ['teacher_second','student_second']:
            t[a]=F(50*count[a],n)
        for a in ['student_ties','teacher_ties']:
            t[a]=count[a]
        for a in ['better','worse','changed']:
            t[a]=count[a] if name=='X' else NA
        for a in ['plus','minus']:
            t[a]=F(50*count[a],n) if name=='X' else NA
        t['net']=v['R']-v['L'] if name=='X' else NA
        t['bound']=100-t['teacher_second'] if name=='X' else NA
        if name=='X':
            assert t['plus']-t['minus']==t['net']<=t['bound']
        diag.append(t)
    summary['D']=summary['W_R']-summary['X_R']
    summary['delta_G']=summary['G_W']-summary['G_X']
    summary['delta_common']=summary['common_W']-summary['common_X']
    return summary,diag

def interval(rows):
    rng=np.random.Generator(np.random.PCG64(SEED))
    sums=np.zeros(10000,dtype=np.int64)
    k=len(rows)//4
    for c in CELLS:
        u=sorted((r for r in rows if r['cell']==c),key=lambda r:int(r['rank']))
        assert [int(r['rank']) for r in u]==list(range(1,k+1))
        v=np.array(list(map(fourths,u)),dtype=np.int64)
        sums+=v[rng.integers(0,k,size=(10000,k),dtype=np.int64)].sum(axis=1)
    sums.sort()
    return tuple(F(100*int(sums[i]),16*k) for i in (249,9749)),sums

def gate(m,ci,drops,sens):
    tests=dict(clear_W=m['clear_W']>=60,clear_X=m['clear_X']>=60,
        within=m['W_R']>=60,gain=m['G_W']>=5,drop=m['D']>=10,lower=ci[0]>0,
        deleted=min(v['D'] for v in drops)>0,limited_X=m['G_X']<=3,room=m['B_X']<80,
        stable=min(v['D'] for v in sens)>0,stable_W=min(v['G_W'] for v in drops)>0)
    groups=[('clear_W','clear_X'),('within','gain'),('drop','lower','deleted'),
            ('limited_X','room'),('stable','stable_W')]
    stage=next((j for j,g in enumerate(groups,2) if not all(tests[x] for x in g)),7)
    return dict(stage=stage,low=ci[0],high=ci[1],**{k:int(v) for k,v in tests.items()})

def compute(rows):
    assert rows
    main,diag=measure(rows,'all')
    summaries=[main]
    for drop in [False,True]:
        for c in CELLS:
            row,details=measure([r for r in rows if (r['cell']==c)!=drop],('omit_' if drop else '')+c)
            summaries.append(row)
            diag.extend(details)
    sens=[measure(rows,name,dead,n)[0] for name,dead,n in [('zero',0,False),('noEOS',5000,True),('wide',10000,False)]]
    ci,sums=interval(rows)
    decision=gate(main,ci,summaries[-4:],sens)
    subset=[r for r in rows if all(F(r[k+'ratio'])<=F(1,20) for k,_,_ in EDGES)]
    sens.append(measure(subset,'tight')[0] if subset else {**dict.fromkeys(main,NA),'scope':'tight','n':0})
    spreads=[]
    for name,ks in [('W',['W']),('X',['X1','X2'])]:
        for what in ['ratio','gap']:
            x=sorted(F(r[k+what]) for r in rows for k in ks)
            n=len(x)
            spreads.append(dict(branch=name,measure=what,n=n,mean=sum(x)/n,
                            **{'p'+str(25*j):x[(n*j-1)//4] for j in range(1,4)}))
    examples=[]
    for mult,kind in [(1,'lowest'),(-1,'highest')]:
        for r in sorted(rows,key=lambda r:(mult*fourths(r),r['qid']))[:5]:
            changes=[]
            for k in ['X1','X2']:
                _,z,a=edge(r,k)
                changes.append((a['R']-1)*z)
            examples.append(dict(kind=kind,qid=r['qid'],cell=r['cell'],D=25*fourths(r),
                                 better=sum(x>0 for x in changes),worse=sum(x<0 for x in changes)))
    return dict(summary=summaries,diagnostics=diag,sensitivity=sens,decision=[decision],
                spreads=spreads,examples=examples,bootstrap=[dict(order=i+1,sum4=int(x)) for i,x in enumerate(sums)])
