"""Wholly synthetic, no network or raw file reads."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path('src/028')))
from decimal import Decimal as D
from fractions import Fraction as F
import align,choose,measure
from run import map_back

def tests():
    n=0
    def ok(x):
        nonlocal n
        assert x
        n+=1
    def reject(func,*args):
        try:
            func(*args)
        except (KeyError,ValueError,AssertionError,TypeError):
            ok(True)
        else:
            raise RuntimeError('invalid example accepted')
    def simulate(values):
        x=tuple(tuple(map(D,r)) for r in values)
        a=choose.primary(x,choose.global_sd([x]))
        b=choose.other(x,choose.backup_sd([x]))
        ok(a['w']==b['w'] and a['front']==b['front'])
        return a
    ref=[(4,1,1),(1,3,3),(1,-20,-20),(0,-19,-19)]
    z=simulate(ref)
    ok(z['front']==(0,1) and z['w']['A']==(0,) and z['w']['F']==(1,))
    for target,expected in enumerate([-1,1,0,0]):
        ok(measure.credit(z['w']['F'],target)-measure.credit(z['w']['A'],target)==expected)
    ok(simulate([v[::-1] for v in ref])['w']['F']==(1,))
    ok(map_back(simulate(ref[::-1]),[3,2,1,0])==(z['front'],z['w']))
    ok(len(simulate([(1,4,0),(2,3,0),(3,2,0),(4,1,0)])['front'])==4)
    ok(simulate([(t,t,t) for t in range(4)])['front']==(3,))
    ok(simulate([(-2,-2,0)]*4)['w']['F']==(0,1,2,3))
    ok(simulate([(1,1,1)]*2+[(0,0,0)]*2)['front']==(0,1))
    ok(simulate([('1e-26',0,0),(0,'1e-26',0),(-1,0,0),(0,-1,0)])['w']['A']==(0,1))
    ok(choose.top({0:D(0),1:D('-1e-24')},choose.TOL)==(0,1))
    ok(choose.top({0:D(0),1:D('-2e-24')},choose.TOL)==(0,))
    ok(align.official([1,1,-2,0])==align.official([1,1,-2,0],True)==F(1,2))
    ok(align.official([1,2,-2,0])==0)
    for s in ['{"a":1,"a":2}','[NaN]','[Infinity]']:
        reject(align.read,s)
    for s in [True,[],[1,2],None]:
        reject(align.numeric,s)
    ok(align.numeric([[1]])==1)
    reject(align.records,dict(subset=['Focus'],id=[],scores=[],text=[],results=[]))
    ok(align.split('<|im_start|>user\n a  b<|im_end|>\n<|im_start|>assistant\nc<|im_end|>')[1:]==('a  b','c'))
    mock='<|im_start|>user\nq<|im_end|>\n<|im_start|>assistant\n'
    ok(align.split(mock+'<think>\n\n</think>\n\nv  w<|im_end|>','Q')[2]=='v  w')
    ok(align.split(mock+'v  w<|im_end|><|endoftext|>','W')[2]=='v  w')
    reject(align.split,mock+'Z<|im_end|>','W')
    ok(align.split([dict(role='user',content='r\r\ns'),dict(role='assistant',content='7')])[1:]==('r\ns','7'))
    ok(align.split('<|begin_of_text|><|start_header_id|>user<|end_header_id|>q<|eot_id|><|start_header_id|>assistant<|end_header_id|>a<|eot_id|>')[1:]==('q','a'))
    def item(i,part,p='p',answers='abcd'):
        return ((part,p,tuple(answers)),7,i,(0,1,2,3),0,'mock')
    rows=[item(0,'Math'),item(1,'Focus')]
    ok(align.align([rows,rows[::-1]])==align.align([rows,rows[::-1]],True))
    ok(align.policy(rows)=='constant')
    reject(align.align,[rows,[rows[0],item(1,'Focus',answers='badc')]])
    reject(align.align,[rows,[rows[0],item(1,'Safety')]])
    reject(align.align,[rows,[rows[0],item(1,'Focus',p='q')]])
    ok(len(align.align([[rows[0],item(1,'Math')]]))==2)
    # Stub 102 Ties with no score, result or text: the input channel must skip all.
    toy=[{'subset':'Ties'}]*102+[{'subset':s} for s,z in align.ANCHORS.items() for _ in range(z[0])]
    ok(len([x for x in align.records(toy) if x['subset']!='Ties'])==1763)
    vals=measure.moments([('p',F(1),F(0)),('p',F(0),F(1)),('q',F(0),F(0))])
    ok(vals['G']==2 and vals['D2']==0 and vals['row_se']>0 and vals['se']==0)
    reject(measure.moments,[('p',F(0),F(1))]*2)
    for args,j in [((1,1,1,3,True),5),((.99,0,0,2,False),2),((1,.99,1,3,True),3),
                   ((1,1,0,3,True),3),((1,1,1,2,True),4),((1,1,1,3,False),4)]:
        ok(measure.gate(*args)==j)
    print(n,'synthetic PASS')

if __name__=='__main__':
    tests()
