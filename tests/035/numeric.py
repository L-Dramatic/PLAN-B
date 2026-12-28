"""Fictitious CPU arrays, isolated mappings, synthetic aggregation and seal gates."""
import sys,tempfile,random,copy
sys.path.insert(0,'src/035')
from unittest.mock import patch
from common import *
import prepare,solver,predict,evaluate,tables,audit,metrics
import numpy as np
from fractions import Fraction as F

def rejected(fn):
    try:
        fn()
    except (AssertionError,ValueError,TypeError,FileNotFoundError,FloatingPointError):
        return
    raise AssertionError('expected block')

def fixture(n):
    order=list(range(8*n))
    random.Random(35035).shuffle(order)
    names=['response_a','response_b','criteria_x','criteria_y','scenario_x','scenario_y']
    return dict(order=order,inverse=[order.index(i) for i in range(8*n)],tokens=list(range(1,8*n+1)),
        hashes=list(range(8*n)),keys=[dict(key='A'+str(i),answer_pair=dict(i=i),hashes={k:str(i)+k for k in names}) for i in range(n)])

def run():
    m=fixture(16)
    plans,stats=prepare.plan(m,4)
    assert sum(r['train_tokens'] for r in stats)==3*sum(m['tokens'])
    assert sum(r['eval_tokens'] for r in stats)==sum(m['tokens'])
    for field in ['key','answer_pair']:
        z=copy.deepcopy(m)
        z['keys'][1][field]=z['keys'][0][field]
        rejected(lambda:prepare.plan(z,4))
    rejected(lambda:prepare.plan(fixture(15),4))
    bad=copy.deepcopy(m)
    bad['tokens'].pop()
    rejected(lambda:prepare.plan(bad,4))
    physical=np.random.randn(128,6)
    X,alt=prepare.restore(physical,m)
    assert np.array_equal(alt[m['order']],physical)
    tr=plans[0]['train']
    def data(x):
        return {k:prepare.projection(x,tr,k) for k in 'KS'}
    orig=data(X)
    assert all(np.array_equal(orig[k][2*j+i],X[q*8+off+2*i]-X[q*8+off+2*i+1])
         for k,off in zip('KS',[0,4]) for j,q in enumerate(tr) for i in [0,1])
    copied=physical.copy()
    copied[plans[0]['positions']]+=10
    held=data(prepare.restore(copied,m)[0])
    changed=X.copy()
    changed.reshape(-1,8,6)[tr,4:]*=2
    swapped=data(changed)
    assert all(np.array_equal(orig[k],held[k]) for k in 'KS')
    assert np.array_equal(orig['K'],swapped['K'])
    assert solver.rms(orig)!=solver.rms(swapped)
    assert solver.rms({'K':orig['K']})==solver.rms({'K':swapped['K']})
    assert solver.rms({'S':orig['S']})!=solver.rms({'S':swapped['S']})
    for k in 'KS':
        records=[]
        theta,res=solver.optimize(orig,k,records.append)
        w2,r2=solver.optimize(held,k)
        assert np.array_equal(theta,w2) and res==r2
        assert all(x['attempts'][-1]<=x['objective']+1e-4*x['alpha']*x['slope'] for x in records[:-1])
        loss,g=solver.independent(orig,k,theta,res['scales'])
        assert abs(loss-res['objective'])<1e-8 and solver.inf(g)<=1e-7
        param=(*res['scales'],theta)
        assert predict.predict(X,param)[0][0]==predict.predict(X[:1],param)[0][0]
        rejected(lambda:predict.single(0.,X[0,1:],param,labels=[1]))
        a,b,info=evaluate.pair_gaps(predict.predict(X,param)[0],X,[(0,1)],[(0,1)],param)
        assert info['error']<1e-9
    for v in [0.,float('inf'),float('nan')]:
        rejected(lambda:solver.rms({'S':np.full((3,2),v)}))
    M=np.random.randn(12,5)
    u=np.tile([1.,-1.],6)
    z=np.random.randn(12)
    w=np.random.randn(5)
    d=np.random.randn(5)
    eps=1e-5
    _,g,p=solver.evaluate(M,z,u,w)
    f1,g1,_=solver.evaluate(M,z,u,w+eps*d)
    f2,g2,_=solver.evaluate(M,z,u,w-eps*d)
    assert abs((f1-f2)/(2*eps)-g@d)<1e-7
    H=solver.hessian(M,p)
    assert solver.inf((g1-g2)/(2*eps)-H@d)<1e-7
    x,err=solver.solve(H,g)
    assert err<1e-9 and np.allclose(x,np.linalg.solve(H,-g))
    obj,grad,_=solver.evaluate(M*0,z*0,u,w)
    assert abs(obj-4*math.log(2)-w.dot(w)/8)<1e-12 and np.array_equal(grad,w/4)
    assert math.isfinite(solver.evaluate(M,1e4*u,u,np.zeros(5))[0])
    assert math.isfinite(solver.evaluate(M,-1e4*u,u,np.zeros(5))[0])
    symmetric=np.array([[1.,1.],[-1.,-1.],[1.,-1.],[-1.,1.]])
    assert solver.optimize({'K':symmetric},'K')[1]['updates']==0
    pairs=[(2,0),(1,2)]
    assert evaluate.group_edges(dict(start=5,order=[1,2,0],inverse=[2,0,1]),pairs)[0]==[(6,7),(5,6)]
    assert evaluate.average([[F(x),F(0)] for x in (1,0,1,1)])==[F(3,4),0]
    with tempfile.TemporaryDirectory(dir=P) as tmp:
        local=Path(tmp)
        def gate(stage):
            if stage=='blind':
                raise FileNotFoundError(stage)
        with patch('common.P',local),patch('common.lock'),patch('evaluate.lock'),patch('common.verify',side_effect=gate) as reader,patch('evaluate.verify',side_effect=gate) as scoring,patch('common.read',return_value={'files':{'edges.jsonl':{'stage':'analysis'}}}):
            rejected(evaluate.edge_projection)
            rejected(evaluate.run)
            reader.assert_called_with('blind')
            scoring.assert_called_with('blind')
        with patch('tables.P',local),patch('builtins.print'):
            data={}
            for s,k in [('original','A')]+[(s,k) for s in SCALES for k in 'KS']:
                flags=[(1,1)]*408+[(1,0)]*281+[(0,1)]*45+[(0,0)]*290
                random.shuffle(flags)
                data[s,k]=[metrics.classify([1,-1 if a else 1,1,-1 if b else 1]) for a,b in flags]
            guardvals={k:[F(j%3,3) for j in range(160)] for k in data}
            tables.report(data,copy.deepcopy(data),guardvals,guardvals,dict(keys=list(range(1024)),routes=[dict(eval=list(range(i*256,(i+1)*256))) for i in range(4)]))
            assert len((local/'frequency.csv').read_text().splitlines())==129
    print('PASS isolation, permutations, projections, folds, scale separation, optimizer, scoring, edges, full synthetic tables')

if __name__=='__main__':
    import math
    init()
    run()
