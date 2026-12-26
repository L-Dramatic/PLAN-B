"""Decision sign and strict cutoff, replayed visibility checks on synthetic paths only."""
from fractions import Fraction as F
import sys
sys.path.insert(0,'src/014')
from store import *
sys.path.insert(1,'tests/014')
import rebuild,release,online,offline,verify,aggregate,pair,schedule,ticks


def gate():
    for d in (0,1,2):
        # G=400, B=400, Lq=392, so D=1 hits the threshold exactly.
        values = {'G':(0,400),'F':(1,405)}
        old = dict(i='G',j='NA',p='1',q='0',cost='0',slack='0',Z='400',vertices='1',
                   G='400',R='400',cap='0',J='0')
        t = dict(G=400,X_R=0,Z_R=400,W=200,V_Q1=48,D=d,dv=2-d,dz=-8+4*d,X_K=0)
        z = rebuild.evaluate('test','all',t,values,{'all':old})
        assert z['critical']==1 and z['below']==(d==2) and z['U_K']==F(2-d,100)
        assert z['X_ratio']=='NA'


def witness(x,L):
    # Reconstruct each action via compatible next-step completions, never by remaining length.
    z = online.run(lambda i:(x[i],L[i]),len(L))
    p = [0]*len(L)
    count = 0
    for t,h,n,mask,E,U,active,first,d,y,arrivals in z['intervals']:
        assert E==sum(p[:h]) and U==sum(p[h:])
        for step in range(1,d+1):
            allowed = False
            if len(active)<4 and h<len(L) and p[h]<L[h]:
                vote = ticks.best(x,p,L,h)
                assert offline.serial(vote+['other'])[0]==h
                W = sum(p[i]+int(i in active) for i in range(h))
                allowed = 20*(p[h]+1)<=W
                assert allowed==(20*(p[h]+1)<=sum(p[:h])+len(active))
                count += 1
            for i in active:
                p[i] += 1
            if allowed:
                p[h] += 1
        assert sum(p[h:])==U+y
    assert p[:len(z['progress'])]==z['progress']
    return count


if __name__=='__main__':
    budget()
    gate()
    cases = [('aaaaa',[11,3,3,3,12]),('aaaaa',[100,20,20,20,100]),
             ('baaaabb',[100,20,20,20,100,20,20]),('aaaaaa',[100,20,20,20,2,1])]
    count = sum(witness(x,L) for x,L in cases)
    tests = read(P/'synthetic.json')
    assert all(sha(Path(k))==h for k,h in tests['tested'].items())
    files = [R/'TASK.md',R/'PROOF.md',*sorted(Path('src/014').glob('*.py')),*sorted(Path('tests/014').glob('*.py'))]
    assert all(compile(f.read_bytes(),str(f),'exec') for f in files if f.suffix=='.py')
    tests.update(passed=True,history=history(),gate_cases=3,witness_ticks=count,preflight=now(),
                 frozen={f.as_posix():sha(f) for f in files})
    save(P/'tests.json',tests)
    sources = [P/'tests.json',P/'synthetic.json']
    save(P/'tests.lock.json',dict(time=now(),files={f.name:sha(f) for f in sources}))
    for f in sources+[P/'tests.lock.json']:
        f.chmod(stat.S_IREAD)
    print('preflight',count,now())
