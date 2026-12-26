"""Invented schedules, counterfactuals, exact group enumeration and gates."""
from itertools import product
from first import run
from second import audit
from analysis16 import direct,counts,TIES,FLAGS,enough,decision
from rebuild import prior


def stage(x,d):
    x = list(x)+['z']*(7-len(x))
    d = list(d)+[10]*(7-len(d))
    def execute(fn):
        issued = []
        def get(j):
            assert j==len(issued)<7
            issued.append(j)
            return d[j],lambda:x[j]
        return fn(get)
    a,b = execute(run),execute(audit)
    assert a==b and a['state']['C4']==sum(a['paid'])
    return a


def examples():
    patterns = {''.join(str(list(dict.fromkeys(h)).index(k)) for k in h) for h in product('abcd',repeat=4)}
    assert len(patterns)==15
    for h in sorted(patterns):
        a = stage(h,[1]*4)
        z = a['state']
        assert z['h']==h and z['u']==0 and z['C4']==4 and z['equal']
        assert z==stage(['wxyz'[int(i)] for i in h],[1]*4)['state']
        if h in TIES:
            assert z['R']==int(h=='0110') and not z['S'] and not z['G'] and z['T']==1
            assert a['e']=='0' and a['l']=='1'
            if h=='0110':
                assert a['obs'][-1][1]==a['e'] and z['R']==z['L']
            for g in ['0','1',None]:
                assert int(a['e']==g)+int(a['l']==g)==int(g!=None)
        else:
            assert not z['T'] and a['l'] is None
    for x in [8191,8192,8193]:
        z = stage('abba',[x]*4)['state']
        assert z['T']==int(x==8191) and z['C4']==4*x
    a = stage('xyzabba',[9,9,9,1,1,1,1])
    assert a['state']['u']==3 and a['paid']==[4,4,4,1,1,1,1] and a['state']['C4']==16
    assert a==stage('rstabba',[40,8,13,1,1,1,1])
    assert stage('baab',[4,1,2,3])['state']['I']==1
    b = stage(['No','','ERR','x'],[0]*4)
    assert all(b['state'][k] for k in FLAGS[:-1]) and len(b['starts'])==4
    assert stage('abcdzz',[1,1,2,2,1,1])['state']['crossing']
    assert stage('abcdefg',[9,9,9,0,0,0,0])['events'][-1][:2]==[0,4]
    for d in product(range(3),repeat=6):
        assert stage('aababb',d)['state']==stage('bbabaa',d)['state']
    return len(patterns)


def stats():
    rows = []
    for i,(h,u,lo,e,l) in enumerate([('0011',0,1,0,1),('0011',0,0,1,0),('0110',1,1,0,1),
                                    ('0110',2,0,1,0),('0101',2,0,0,0),('0011',0,1,0,1)]):
        r = stage(h,[1 if lo else 8192]*4)['state']
        rows.append(dict(r,qid=str(i),yE=e,yL=l,low=lo,tie=1,flag=i==0,side='AB'[i%2],cell='D',fold=i%5))
        rows[-1]['u'] = u
    a = direct(rows)
    assert a==counts.compute(rows)
    assert a['omit0'][3]['00110'][-1]==0 and a['all'][3]['01013']==(0,0,0,0,0,0)
    assert a['all'][2]['L']>a['all'][2]['E'] and a['omit0'][2]['L']==a['omit0'][2]['E']
    def best(t):
        k = a[t][2]
        top = max(v for j,v in k.items() if j!='T')
        return {j for j,v in k.items() if j!='T' and v==top}
    assert any(best(k)!=best('all') for k in a if k.startswith('omit'))
    checked = 0
    for label,func in [('H',lambda r:r['h']),('HU',lambda r:(r['h'],r['u']))]:
        keys = list(dict.fromkeys(map(func,rows)))
        scores = []
        for flags in product('EL',repeat=len(keys)):
            mp = dict(zip(keys,flags))
            scores.append(sum(r['y'+mp[func(r)]] for r in rows))
            checked += 1
        assert max(scores)==a['all'][2][label]
    assert enough([dict(n=30,questions=5)]*2)
    assert not enough([dict(n=29,questions=5)]*2) and not enough([dict(n=30,questions=4)]*2)
    x = dict(old_match=1,h0='0110',m0=2,tie=1,yE=0,yL=1,y0=0,u=2,p0_num=1,p0_den=2)
    assert prior(x)==(1,1)
    assert prior(dict(x,p0_num=0,yL=0))==(0,0)
    return checked


def test():
    return dict(patterns=examples(),short_schedules=729,enumerated_maps=stats())
