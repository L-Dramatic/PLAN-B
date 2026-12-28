import sys,runpy
sys.path.insert(0,'src/034')
import portable
import torch as t
# Exercise the updated optimizer checks on exactly the same synthetic suite.
runpy.run_path('tests/034/numeric.py')
x=t.eye(1024,dtype=t.float64)*2
x[0,1]=x[1,0]=.5
b=t.ones(1024,dtype=t.float64)
v=portable.cholesky(x,b)
assert abs(v[0]-.4)<1e-12 and abs(v[1]-.4)<1e-12 and (v[2:]-.5).abs().max()<1e-12
print('PASS FP64 Cholesky direct reference')
