"""Fiction only. No project data required."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src/039'))
from stats import *
from predict import score,both
from build import words,masked,layout,norm,check_fields,COLS,mapping
from history import bridge,identity,join
from unittest.mock import patch

def reject(fn,*args):
    try:
        fn(*args)
    except (AssertionError,PermissionError,KeyError,ValueError,FileNotFoundError):
        return
    raise AssertionError('bad fixture accepted')

def test():
    assert words('Ａ_β Ａ…１２ ① Straße! É e\u0301')=={'a','β','12','1','strasse','é'}
    assert words('x x X')=={'x'} and not words(' ._!')
    assert both(['a','b'],['b','c','d'])==[[2,5]]*2
    for a,b in [([],[]),([],['z']),(['x'],[])]:
        assert both(a,b)==[[0,1]]*2
    assert both(['a'],['a'])==[[1,1]]*2
    row=list(map(words,['p','p a','b p','x p','y','x a p','y b p']))
    for h in CONDS:
        v,sz=masked(row,h)
        assert all(v[j][0]==v[j+1][0] for j in [0,2])
        assert v[0][1]==v[2][1] and v[1][1]==v[3][1]
        assert masked(row[:-1]+[{'w'}],h)[0][:2]==v[:2]
        if h.startswith('A'):
            assert masked(row[:3]+[set(),set()]+row[5:],h)[0]==v
        if h=='K':
            assert masked(row[:1]+[set(),set()]+row[3:],h)[0]==v
        assert sz['mask']==dict(A=1,A0=0,K=1,K0=3)[h]
    for x,y in product(range(-2,3),repeat=2):
        cells=[[max(t,0),2] for t in (x,-x,y,-y)]
        v=fractions(cells)
        assert v==integers(cells)==derive(sign(x),sign(y),sign(x-y))
        for order,m in [([1,0,3,2],-1),([2,3,0,1],-1),([3,2,1,0],1)]:
            perm=[cells[i] for i in order]
            assert fractions([perm[order.index(i)] for i in range(4)])==v
            for k in ('z','w'):
                assert integers(perm)[k]==m*v[k]
    for args in product(V,repeat=4):
        assert math.prod(bridge(*args))==identity(*args)
    assert interval([])['D']=='NA' and interval([0])['lo']=='NA'
    assert interval([1]*4)['constant']==1
    assert decision(interval([0]*1024),[0]*4)['first']==4
    for d,result in [(1,2),(-1,3)]:
        for s in [102,103]:
            v=[d]*s+[0]*(1024-s)
            r=interval(v)
            assert interval(v,True)==r
            assert decision(r,[d,d,s*d-2*d,0])['first']==(4 if s==102 else result)
            assert decision(r,[d,(s-1)*d,0,0])['first']==4
            assert decision(r,[d]*4,True)['first']==1
        # Mean 49 and standard error 25 produce an exact zero endpoint.
        edge=interval([24*d,74*d])
        assert decision(edge,[d]*4)['first']==4
    meta=[]
    for i in range(4):
        raw={k:k+str(i) for k in COLS}
        item=dict(index=i,key=sig(norm(raw['prompt'])),hashes={k:sig(v) for k,v in raw.items()},
                  answer_pair=sig(sorted(raw[k] for k in COLS[1:3])))
        check_fields(item,raw)
        for k in COLS:
            reject(check_fields,item,{**raw,k:'?'})
        reject(check_fields,dict(item,key='?'),raw)
        meta.append(item)
    lens=[1,2]*16
    assert mapping(json.dumps(dict(keys=meta,length=lens)))==(meta,lens)
    qs=layout(meta,lens,4)
    reject(layout,meta[:-1],lens,4)
    reject(layout,[meta[1]]+meta[1:],lens,4)
    rows=[dict(**q,data={}) for q in qs]
    reject(join,qs,rows[:-1])
    reject(join,qs,rows[:3]+[rows[0]])
    reject(join,qs,[dict(rows[0],fold=9)]+rows[1:])
    reject(join,qs,[dict(rows[0],key='?')]+rows[1:])
    reject(check_route,[1,0],[0,1],2)
    reject(require_order,'history',[dict(stage='preflight',exit=0)])
    for stage in ('test','build','predict','main'):
        assert not permitted(stage,OLD)
        reject(source,stage,OLD)
    with patch('core.sha',return_value='new'),patch('core.read',return_value=dict(protocol='old')):
        reject(lock)
    print('PASS Unicode, masks, Dice, swaps, 25 states, 81 bridges, moments, gates, joins and stage checks')
if __name__=='__main__':
    test()
