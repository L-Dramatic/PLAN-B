"""Pre-freeze checks. All matrices here are constructed, never fetched."""
import sys,subprocess,math,time
sys.path.insert(0,'src/025')
from source import *
import numpy as np
import audit,model as m,rebuild as v,run

passed=[]
def reject(label,func,*args):
    try:
        func(*args)
    except (AssertionError,PermissionError):
        passed.append(label)
        return
    raise AssertionError(label)

def toy(pairs):
    return np.array([tuple(row)*4 for row in pairs],dtype=np.int64)

def test():
    start=time.time()
    assert subprocess.run(['git','check-ignore','-q','.private/025/raw/any']).returncode==0
    assert not subprocess.check_output(['git','ls-files','.private/025'])
    reject('outside whitelist',read,'synthetic')
    if not (R/'protocol.json').exists():
        reject('prefreeze guard',read,list(whitelist())[-1])
    reject('bad digest',validate,'docs/RESULTS.md',b'toy')
    reject('config mismatch',audit.config,'- name: t1\n  name: Wrong\n- name: positive_random',ST[0],'R')
    obj=dict(task_ids=[' A','A','b'],correct=['00000000','00000001','11111111'])
    tab=audit.index(obj,ST[0],'T',3)
    for name,change in [('duplicate',dict(task_ids=['a','a','b'])),('missing',dict(task_ids=['a','b'])),
                        ('student',dict(student=ST[1])),('wrong protocol',dict(protocol=dict(EVAL,seed=1))),
                        ('wrong width',dict(correct=['100']*3)),('invalid binary',dict(correct=['00000002']*3))]:
        reject(name,audit.index,obj|change,ST[0],'T',3)
    keys=[(s,g) for s in ST for g in METHOD]
    tables=dict.fromkeys(keys,tab)
    reordered=tables|{keys[1]:dict(reversed(list(tab.items())))}
    assert audit.join(reordered)==audit.join(tables)
    reject('mismatched sets',audit.join,tables|{keys[0]:{'A':'00000000'}})
    passed.append('shuffled full ID alignment, no normalization')
    np.testing.assert_allclose(m.H,v.E.T,atol=1e-15,rtol=0)
    for beta in [0.,-1.,1.]:
        p=m.probabilities([beta])[0]
        q=v.recurrence(np.array([beta]),True)[0]
        for t,r in enumerate(p):
            a=max(0,t-8)
            b=min(t,8)+1
            assert list(np.flatnonzero(r))==list(range(a,b))
            np.testing.assert_allclose(r[a:b],q[t,:b-a],atol=1e-14)
            if beta==0:
                assert np.allclose(r[a:b],r[a:b][::-1]) and abs(r@m.U-t/2)<1e-13
                assert np.max(abs(r@m.DIFF[t]))<1e-14
    passed.append('36 enumeration cases, all 17 supports and symmetry')
    for pairs,beta,d in [([(1,0,0)]*2+[(0,1,0)],math.log(2),0), ([(1,0,0),(7,8,7)],0,-50),
                   ([(0,0,0),(8,8,8),(8,0,0),(0,8,0)],0,0)]:
        a=toy(pairs)
        tab=m.full(a)
        v.verify_fit(a,tab['summary'],tab['strata'],tab['diagnostics'],tab['joint'])
        r=tab['summary'][0]
        assert abs(r['D']-d)<1e-10 and abs(r['beta']-beta)<1e-10
    a=toy([(8,0,0),(0,0,0),(3,2,1),(1,0,0),(8,8,8)])
    rev=a.reshape(-1,4,3)[:,:,[1,0,2]].reshape(-1,12)
    pos=m.full(a)['summary'][0]
    neg=m.full(rev)['summary'][0]
    for k in ['beta','D','D_pair','pair_B8']+['delta'+str(i) for i in m.K]+['B'+str(i) for i in m.K]:
        assert abs(pos[k]+neg[k])<1e-9
    matched=m.full(toy([(8,8,8),(0,0,0)]*2+[(1,0,0),(0,1,0)]))
    varied=m.full(toy([(8,0,0),(0,8,0)]*2+[(1,0,0),(0,1,0)]))
    assert [z['n'] for z in matched['diagnostics'][:2]]==[1,1]
    assert [z['n'] for z in varied['diagnostics'][:2]]==[3,3]
    passed.append('analytic roots, signs, four cells, re-paired marginals')
    for triples,pi,expected in [([(2,1,1)],1,0),([(0,0,0)],'NA',0),([(1,0,0)],1,100),([(0,1,0)],0,-100)]:
        assert m.paired(*np.array(triples).T)==(pi,expected)
    for x,y,code in [(0,8,-1),(8,0,1),(0,0,2),(8,8,2)]:
        f=m.counts(np.array([[x]]),np.array([[y]]))
        for solve in (m.fit,v.solve):
            _,flag,res,B=solve(f,np.array([x]))
            assert flag[0]==code and abs(res[0])<1e-12 and B[0]==100*((x>0)-(y>0))
    passed.append('paired sensitivity including unidentified, supports at both endpoints')
    for D,l,ds,leave,pair,expected in [(.49,1,[1]*4,[1]*4,1,2),(.5,0,[1]*4,[1]*4,1,3),
              (.5,.1,[1,1,1,-1],[1,1/3,1/3,1/3],1,5),(1,.1,[2,1,1,-1],[0,.1,.1,.1],1,4),
              (1,.1,[1]*4,[1]*4,-1,4),(.5,.1,[1,1,0,0],[.3]*4,1,4)]:
        assert m.stage(D,l,ds,leave,pair)==expected
    assert v.verdict(np.array([3.,1.,1.,-2.]),1,.1)==4
    assert v.verdict(np.array([1.,1.,1.,-1.]),1,.1)==5
    passed.append('stage equality and sign tests')
    arr=np.hstack([a[:,:3],rev[:,:3],a[:,:3],rev[:,:3]])
    idx=np.array([[2,2,1,0,4],[0,1,2,3,4]])
    stats=m.draw_rows(arr,idx)
    for i,z in enumerate(idx):
        rows=arr[z]
        ds=v.independent_case(rows)[2]
        for j in range(4):
            assert abs(ds[j]-stats['D_'+str(j)][i])<1e-9
        assert abs(stats['D'][i]-ds.mean())<1e-9
    passed.append('whole problems repeated, all four students retained')
    result=dict(passed=True,tests=passed,version=run.snapshot(),at=now(),wall=time.time()-start,
                cpu=time.process_time(),peak=run.peak())
    print(passed)
    if not (R/'protocol.json').exists():
        dump(P/'tests.json',result)

if __name__=='__main__':
    test()
