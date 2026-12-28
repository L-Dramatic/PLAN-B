"""Fiction only, standard library."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src/037'))
from metrics import *
from baseline import partition,restore

def reject(fn,*args):
    try:
        fn(*args)
    except (AssertionError,ValueError,KeyError,FileNotFoundError,PermissionError):
        return
    raise AssertionError('invalid toy accepted')

def test():
    for g in product((-1.,0.,1.),repeat=4):
        assert features(g)==features(g,True)
        for i,k in [(0,'K'),(2,'S')]:
            d=info(*g[i:i+2])
            assert (d['cls']=='P')==features(g)[k] and d==info(*g[i:i+2],True)
    assert info(1e-300,-2e-300)['cls']=='P'
    assert moments([],[])['pp']=='NA' and moments([1],[1])['lo']=='NA'
    assert moments([1,0],[1,0])['constant']==1
    assert stop(2,2,False,3,3,False)==5
    assert stop(2,3,False,3,4,True)==4
    assert stop(2,2,True,4,4,True)==3 and stop(5,4,False,2,4,False)==3
    assert stop(0,-1,True,0,0,True)==2 and stop(0,0,True,0,0,True,True)==1
    assert stop(100*F(20,1024),4,False,3,3,False)==3 and stop(100*F(21,1024),4,False,3,3,False)==5
    assert lower_le(moments([0]*8,[0]*8),F('2.2414'),0,False)
    assert not lower_le(moments([F(-1,50)]*8,[0]*8),F('1.96'),-2,True)
    assert lower_le(moments([F(-21,1000)]*8,[0]*8),F('1.96'),-2,True)
    keys=[str(i) for i in range(16)]
    fold=partition(keys,4)
    reject(partition,keys[:-1]+['0'],4)
    meta=([(x,('x','y')) for x in keys],[12,12]*64,[77]*128)
    records=[]
    for key in keys:
        for tag in ['A']+[str(fold[key])+'_'+s+'_'+h for s in ('shared','native') for h in 'KS']:
            g=[2.,-1.,1.,1.] if 'shared' in tag else [1.,-1.,1.,-1.]
            records.append(dict(key=key,model=tag,g=g,direct=g,**classify(g)))
    reject(restore,meta,records[1:],4)
    reject(restore,meta,records+[records[0]],4)
    reject(restore,meta,[dict(records[0],model='bad'),*records[1:]],4)
    reject(restore,meta,[dict(records[0],g=[float('inf')]*4),*records[1:]],4)
    pool,_=restore(meta,reversed(records),4)
    for i,q in enumerate(pool):
        q['data']['R']=q['data']['nativeK']
        q['data']['B']=q['data']['nativeS']
        for j,h in enumerate('MX'):
            g=list(list(product([-1.,0.,1.],repeat=4))[i*2+j])
            q['data'][h]=dict(g=g,direct=g)
    guards={(a,f):[F(1,2),F(1,3)] for a in 'ABMX' for f in FOLDS}
    tables=main_tables(pool,guards,'g')
    equivalent(tables,main_tables(pool,guards,'direct'))
    diags=diagnostics(pool,'g',False)
    equivalent(diags,diagnostics(pool,'direct',False),True)
    assert all(q['T'] and q['B']['S'] for q in pool)
    print('PASS 81 signs, strict/tiny/ties, limits and priority, joins, different old T and B, tables')

if __name__=='__main__':
    test()
