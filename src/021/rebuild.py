"""Independent public audit. No private files and no formal aggregation imports."""
from pathlib import Path
import json,hashlib,csv
from fractions import Fraction as F
from collections import Counter
import numpy as np

root=Path('reports/021')
cells=['E1L1','E1L2','E2L1','E2L2']

def read(name):
    with (root/(name+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))

def order(q):
    return hashlib.sha256(('PLAN-B-021-v1|'+q).encode()).digest(),q

def flowcheck(flow,eligible):
    assert len(eligible)==len(set(r['qid'] for r in eligible))==794
    K=min([48]+[int(r['eligible']) for r in flow])
    selected=[]
    for c,num,z in zip(cells,[188,180,222,204],flow,strict=True):
        group=[r for r in eligible if r['cell']==c]
        ok=sorted([r['qid'] for r in group if int(r['eligible'])],key=order)
        assert z['cell']==c and len(group)==num==int(z['parent'])
        assert len(ok)==int(z['eligible'])==num-int(z['lost'])
        use=ok[:K] if K>=32 else []
        assert len(use)==int(z['selected'])==len(ok)-int(z['held'])
        assert all(int(r['rank'])==(use.index(r['qid'])+1 if r['qid'] in use else 0) for r in group)
        selected.extend((c,q,i) for i,q in enumerate(use,1))
    return K,selected

def decision(rows,out):
    rows=sorted(rows,key=lambda r:(r['cell'],order(r['qid'])))
    k=len(rows)//4
    for r in rows:
        for col in ['d','dn']:
            assert int(r['W'+col])+int(r['X1'+col])==int(r['X2'+col])
        for e in ['W','X1','X2']:
            assert F(r[e+'ratio'])<=F(1,10)
            assert all(int(r[e+v]) in [-1,0,1] for v in ['S','R','N'])
    results={}
    per=[]
    for expected in out['summary']+out['sensitivity']:
        tag=expected['scope']
        cut={'zero':0,'wide':10000}.get(tag,5000)
        data=rows
        if tag in cells:
            data=[v for v in rows if v['cell']==tag]
        if tag.startswith('omit_'):
            data=[v for v in rows if v['cell']!=tag[5:]]
        if tag=='tight':
            data=[v for v in rows if max(F(v[t+'ratio']) for t in ['X1','X2','W'])<=F(1,20)]
        assert len(data)==int(expected['n'])
        if not data:
            assert tag=='tight' and expected['D']=='NA'
            continue
        ck={}
        for b in ['X','W']:
            votes=Counter()
            losses=Counter()
            counts=Counter()
            labels=['X1','X2'] if b=='X' else ['W']
            n=len(labels)*len(data)
            for index,r in enumerate(data):
                both=0
                for e in labels:
                    x=int(r[e+('dn' if tag=='noEOS' else 'd')])
                    target=-1 if x< -cut else 1 if x>cut else 0
                    R=int(r[e+('N' if tag=='noEOS' else 'R')])
                    S=int(r[e+'S'])
                    rules={'U':0,'R':R,'G':-S,'S':S}
                    rules.update({'E':-1,'L':1} if b=='X' else {'first':-1,'last':1})
                    counts['joint%d%d'%(1+R,1+target)]+=1
                    counts['clear']+=abs(target)
                    counts['t']+=R
                    counts['z']+=target
                    def points(act):
                        return 1 if not target or not act else 2*int(act==target)
                    for a,u in rules.items():
                        votes[a]+=points(u)
                        counts['tie_'+a]+=int(u==0)
                        losses[a]+=2*max(0,x)-(2 if u>0 else 0 if u<0 else 1)*x
                    change=points(R)-points(1)
                    counts['plus']+=max(change,0)
                    counts['minus']-=min(change,0)
                    counts['better']+=int(change>0)
                    counts['worse']+=int(change<0)
                    counts['changed']+=int(R!=1)
                    both+=points(R)
                if tag=='all':
                    if b=='X':
                        per.append(-both)
                    else:
                        per[index]+=2*both
            for a,u in votes.items():
                ck[b+'_'+a]=F(50*u,n)
            choices=['S','G','U']+(['E','L'] if b=='X' else [])
            best=max(votes[a] for a in choices)
            assert expected['best_'+b]==''.join(a for a in choices if votes[a]==best)
            ck['B_'+b]=F(50*best,n)
            ck['G_'+b]=F(50*(votes['R']-best),n)
            ck['clear_'+b]=F(100*counts['clear'],n)
            ck['common_'+b]=F(50*(votes['R']-max(votes[a] for a in choices[:3])),n)
            if tag in ['all',*cells] or tag.startswith('omit_'):
                t,=[v for v in out['diagnostics'] if v['scope']==tag and v['kind']==b]
                for a in votes:
                    assert F(t['loss_'+a])==F(losses[a],2000000*n)
                for a in t:
                    if a.startswith(('joint','tie_')) and t[a]!='NA':
                        assert int(t[a])==counts[a]
                for a,y in [('teacher_second','t'),('student_second','z')]:
                    assert F(t[a])==50+F(50*counts[y],n)
                if b=='X':
                    assert all(F(t[a])==F(50*counts[a],n) for a in ['plus','minus'])
                    assert all(int(t[a])==counts[a] for a in ['changed','better','worse'])
                    assert F(t['net'])==ck['X_R']-ck['X_L'] and F(t['bound'])==100-F(t['teacher_second'])
        ck['D']=ck['W_R']-ck['X_R']
        ck['delta_G']=ck['G_W']-ck['G_X']
        ck['delta_common']=ck['common_W']-ck['common_X']
        for a,v in ck.items():
            assert v==F(expected[a]),(tag,a)
        results[tag]=ck
    rng=np.random.Generator(np.random.PCG64(21021))
    offsets=np.concatenate([rng.integers(0,k,size=(10000,k),dtype=np.int64)+i*k for i in range(4)],axis=1)
    arr=sorted(int(x) for x in np.array(per)[offsets].sum(axis=1))
    assert arr==[int(r['sum4']) for r in out['bootstrap']]
    lo,hi=(F(25*arr[i],len(rows)) for i in [249,9749])
    m=results['all']
    drop=[results['omit_'+c] for c in cells]
    if min(m['clear_X'],m['clear_W'])<60:
        j=2
    elif m['W_R']<60 or m['G_W']<5:
        j=3
    elif m['D']<10 or lo<=0 or any(r['D']<=0 for r in drop):
        j=4
    elif m['G_X']>3 or m['B_X']>=80:
        j=5
    elif any(results[t]['D']<=0 for t in ('zero','noEOS','wide')) or min(r['G_W'] for r in drop)<=0:
        j=6
    else:
        j=7
    d=out['decision'][0]
    assert (F(d['low']),F(d['high']),int(d['stage']))==(lo,hi,j)
    for v in out['spreads']:
        col=v['measure']
        data=sorted(F(r[t+col]) for r in rows for t in (['W'] if v['branch']=='W' else ['X1','X2']))
        assert F(v['mean'])==sum(data)/len(data)
        for p in [25,50,75]:
            assert F(v['p'+str(p)])==data[(len(data)*p+99)//100-1]
    for v in out['examples']:
        i=next(i for i,r in enumerate(rows) if r['qid']==v['qid'])
        assert F(v['D'])==per[i]*25
    return j

if __name__=='__main__':
    if not __debug__:
        raise ValueError('assertions required')
    for name,rec in json.loads((root/'manifest.json').read_bytes()).items():
        b=(root/name).read_bytes()
        assert len(b)==rec['bytes'] and len(b.splitlines())==1+rec['rows'] and hashlib.sha256(b).hexdigest()==rec['sha256']
    k,sel=flowcheck(read('flow'),read('eligibility'))
    if (root/'repeat.csv').exists():
        rows=read('repeat')
        assert sel==[(r['cell'],r['qid'],int(r['rank'])) for r in rows]
        stage=decision(rows[::-1],{k:read(k) for k in ['summary','diagnostics','decision','sensitivity','bootstrap','spreads','examples']})
        print('Rebuilt',len(sel),'questions, K',k,'stage',stage)
    else:
        stage=int(read('decision')[0]['stage'])
        assert stage==(2 if k<32 else 1)
        print('Material evidence only, K',k,'stage',stage)
