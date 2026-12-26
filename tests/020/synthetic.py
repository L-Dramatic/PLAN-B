"""No empirical examples. Matched denominators and leakage checks."""
from fractions import Fraction as F
from itertools import product
import io,pickle,numpy as np
import bind,pairs,actions,bridge,metrics as m,verify,rebuild
from source import half


def toy_score(codes):
    g = {}
    for cat,vals in codes.items():
        r = dict(n=len(vals))
        for k in m.RULES:
            v = [{'L':2,'E':0,'U':1}[k]]*len(vals) if k in 'LEU' else vals
            r[k+'2'],r[k+'T'] = v.count(2),v.count(1)
        g[cat] = r
    return g


def blind(raw):
    # Discard the two label fields on projection; same code paths used on the archive.
    ids = [{0:(1,0),1:(1,1),2:(33,0)},{0:(937,0),3:(937,1),4:(969,0)}]
    shared,ref = bind.split(ids)
    meta,scores = {},{}
    for group in ids:
        for q,loc in group.items():
            responses,x,_,_ = raw[loc]
            meta[loc] = pairs.qualify(responses,{})
            scores[loc] = x
    seen = {}
    e,l = [pairs.qualify(raw[d[0]][0],seen) for d in ids]
    table = {0:(pairs.edges(e,l)[0],pairs.edges(e,e,True)[0],pairs.edges(l,l,True)[0],0)}
    return pickle.dumps((shared,ref,meta,table,actions.build(ids,shared,ref,meta,table,scores)))


def tests():
    assert list(map(half,[1,32,33,64,937,968,969,1000]))==['E1','E1','E2','E2','L1','L1','L2','L2']
    for s in [65,936]:
        try:
            half(s)
        except AssertionError:
            continue
        raise AssertionError
    h = [-4,-2,-2,-1]
    xs = [-5,-4,-3,-2,-1,0]
    target = [0,F(1,8),F(1,4),F(1,2),F(7,8),1]
    for shift in (0,13):
        pool = [a+shift for a in h]
        query = [a+shift for a in xs]
        assert [actions.rank(pool,x) for x in query]==target
        assert dict(verify.scan(pool,dict(enumerate(query))))==dict(enumerate(target))
    assert actions.scale(np.array([-.0000005,-.0000015]))==-1
    assert actions.decide((1,1,2,3),(1,1,2,3))==bytes([2,0,1,1,1,1,1,1])
    assert actions.decide((1,1,1,1),(2,1,2,1),True)==bytes([2,1,1])
    end = 151643
    def seq(n,v):
        return np.array([v]*(n-1)+[end],dtype='<i4')
    def block(items,seen):
        return pairs.qualify(items,seen)
    seen = {}
    e = block([seq(100,1),seq(100,1),seq(1,2),seq(2,3),np.array([end,end]),np.array([2,3])],seen)
    l = block([seq(110,4),seq(111,5),seq(100,1),seq(105,6),seq(106,7),seq(4096,2)],seen)
    assert e[0]==[0,3] and l[3][-1]
    assert pairs.edges(e,l)==([(0,0,1,0),(0,3,1,1),(0,4,1,0)],1)
    assert not pairs.edges(block([],{}),l)[0]
    a = toy_score({'10':[0],'01':[2],'00':[1],'11':[1]})
    b = toy_score({'10':[1],'01':[1]*9,'00':[],'11':[]})
    assert m.balanced(a,'C')==1 and m.balanced(a,'L')==F(1,2)
    assert m.value(a,'C')==(F(3,4),F(1,2),F(1,4),0,F(1,2))
    assert m.value(a,'L')[0]==F(1,2)
    assert m.value(b,'L')[0]==F(9,10) and m.value(b,'C')[0]==m.balanced(b,'C')==F(1,2)
    assert m.avg(m.balanced(g,'C') for g in [a,b])==75
    assert m.avg(m.value(g,'C')[0] for g in [a,b])==F(125,2)
    assert not m.support(toy_score({'10':[],'01':[0],'00':[],'11':[]}))
    rules = {'10':[0,1],'01':[2,2,1],'00':[2],'11':[0,2]}
    u = toy_score(rules)
    v = toy_score({k[::-1]:[2-x for x in vals] for k,vals in rules.items()})
    assert m.balanced(u,'C')==m.balanced(v,'C')
    assert m.value(u,'C')[0]==m.value(v,'C')[0] and m.value(u,'C')[1]+m.value(v,'C')[1]==1
    raw = {loc:([seq(10,10+j),seq(11,22+j)],[F(-2),F(-3)],[0,1],1)
           for j,loc in enumerate([(1,0),(1,1),(33,0),(937,0),(937,1),(969,0)])}
    assert blind(raw)==blind({k:(x,y,[1,0],0) for k,(x,y,_,_) in raw.items()})
    assert bind.split([{1:(1,'u'),2:(2,'k')},{1:(940,'z'),3:(945,'u')}])==([1],[2,3])
    try:
        actions.build([{},{}],[0],[0],{},{},{})
    except AssertionError:
        pass
    else:
        raise AssertionError
    mock = ({'f'*24:(b'aaa',[(1,0)])},{(1,0):'u'},{b'aaa':{'private'}},{})
    assert list(bridge.extract(io.BytesIO(pickle.dumps(mock,protocol=5))))==[(b'aaa','f'*24)]
    assert m.decision(256,[32]*4,55,3,[1]*4)=='signal'
    assert m.decision(255,[32]*4,55,3,[1]*4)=='support'
    assert m.decision(256,[31]*4,55,3,[1]*4)=='support'
    assert m.decision(256,[32]*4,55,3,[1]*4,False)=='blocked'
    assert m.decision(256,[32]*4,55,3,[1,0,1,1])=='stop'
    assert m.decision(256,[32]*4,55,2,[1]*4)=='stop'
    assert m.avg([])=='NA'
    # Removing a cell forces a new strongest baseline.
    for r in a.values():
        r['S2'],r['ST'] = 0,r['n']
    for r in b.values():
        r['R2'],r['RT'] = 0,r['n']
    b['10']['S2'],b['10']['ST'] = 0,0
    scores = {0:a,1:a,2:b}
    assert 'R' in m.balance('all',[0,1,2],scores,[])['control']
    assert 'S' in m.balance('drop',[2],scores,[])['control']
    return dict(rank_cases=12,blind_bytes='identical',toy_B='75',toy_V='62.5',
       tested='boundaries, overlap, duplicate, EOS, loop, empty, ties, missing direction, four classes, swap, reuse, deletion, gate, mapping isolation')
