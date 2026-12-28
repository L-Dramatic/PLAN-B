"""Fiction only. No historical data or private inputs."""
import sys,json,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src/036'))
from tables import *
from exact import rational,integers,bounds,category
from public import audit,check

def reject(fn,*args):
    try:
        fn(*args)
    except (AssertionError,KeyError,ValueError):
        return
    raise AssertionError('unexpected acceptance')

def test():
    cases=[((6,-2,5,1),1,1),((6,-2,1,5),-1,-1),((1,-2,3,2),0,0),
           ((4,-2,3,1),1,0),((2,-6,-1,-5),1,1),((3,-1,2,2),0,0),
           ((2,-1,4,2),0,0),((1,-1,1e-310,-1e-310),1,1)]
    for v,p,r in cases:
        x=tuple(map(float,v))
        res=rational(x)
        assert (res['raw'],res['stress'])==(p,r) and res==integers(x)
    for a,b,c,d in product([-2.,-1.,0.,1.,2.],repeat=4):
        w=(a,b,c,d)
        v=rational(w)
        assert v==integers(w)
        for k in ('raw','stress'):
            assert v[k]==rational((-b,-a,-d,-c))[k]==rational(tuple(z*8 for z in w))[k]
            assert v[k]==-rational((a,b,d,c))[k]
    assert rational((4.,-2.,1.5,2.))['raw']==-1
    assert classify((0.,-1.,-2.,1.))['types']==['tie','reverse']
    assert classify((1.,2.,-2.,-1.))['types']==['a','b']
    assert category(0,-1)=='ordered_fail' and category(0,0)=='unordered_fail'
    bounds(325,171,289,135)
    bounds(325,171,289,171)
    reject(bounds,325,171,289,134)
    reject(bounds,325,171,289,172)
    for n,p,m in [(0,0,0),(1,1,0),(8,8,0),(11,5,1)]:
        check(paired(n,p,m),n,p,m)
    assert paired(2,0,0)['constant']==1
    good=flags(3,0.001,3,1,1,1,1,1,1)
    assert decide(good)==5 and decide(good,True)==4 and decide(good,True,True)==1
    assert decide(flags(0,-1,0,0,0,0,0,0,0))==2
    for args in [(2.99,1,4),(3,0,4),(4,1,2)]:
        assert decide(flags(*args,0,0,0,0,0,0))==3
    for i in range(6):
        z=[1]*6
        z[i]=0
        assert decide(flags(3,1,3,*z))==4
    move=movement(list(product(['pass','ordered_fail','unordered_fail'],repeat=2))+[('ordered_fail','pass')])
    assert move['gain']==1 and move['O']==0 and move['drift']==-1
    size=8
    keys=['toy'+str(i) for i in range(32)]
    fold=partition(keys,size)
    reject(partition,keys[:-1]+keys[:1],size)
    mapping=dict(keys=[dict(key=k,hashes=dict(criteria_x='x',criteria_y='y')) for k in keys],
                 length=[10,11]*128,tokens=[31]*256)
    meta=project(json.dumps(mapping))
    rows=[]
    for i,key in enumerate(keys):
        for tag in ['A']+[f'{fold[key]}_{s}_{a}' for s in scales for a in 'KS']:
            v=cases[(i+int(tag.endswith('S') and i%5==1))%6][0]
            if tag=='A':
                v=(1,1 if i%2 else -1,1,1 if i%4<2 else -1)
            if tag.endswith('S') and i%7==1:
                v=(1,1,1,-1)
            g=list(map(float,v))
            rows.append(dict(key=key,model=tag,g=g,direct=g,**classify(g)))
    reject(restore,meta,rows[:-1],size)
    reject(restore,meta,rows+[rows[0]],size)
    reject(restore,meta,[rows[0],dict(rows[1],model=f'{(fold[keys[0]]+1)%4}_shared_K'),*rows[2:]],size)
    random.Random(36036).shuffle(rows)
    pool,info=restore(meta,rows,size)
    assert [q['key'] for q in pool]==keys and info['overlap']==[2]*4
    ref,base=rebuild(pool)
    assert len(ref['counts'])==25 and len(ref['frequency'])==128 and len(ref['diagnostics'])==8
    out=process(pool,False)
    out['baseline']=base
    assert audit(out,False)==out['decision'][0]['trigger']
    print('PASS fixed examples, 625 symmetry and exact stress checks, classifications, bounds, key joins, invalid records, moments, priority, full toy analysis and independent aggregates')

if __name__=='__main__':
    test()
