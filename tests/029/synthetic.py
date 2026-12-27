"""Only invented cases and task-provided synthetic examples."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path('src/029')))
from decimal import Decimal as D
from fractions import Fraction as F
import blind,measure,source

def run():
    count=0
    def check(ok):
        nonlocal count
        assert ok
        count+=1
    def rejects(fn,*args):
        try:
            fn(*args)
        except (ValueError,KeyError,AssertionError,TypeError):
            check(True)
        else:
            raise AssertionError('invalid toy accepted')
    def test(values):
        x=tuple(tuple(map(D,row)) for row in values)
        z=blind.primary(x,True)
        check(z==blind.independent(x))
        for change in [tuple(tuple(v+(8,-5,2)[i] for i,v in enumerate(row)) for row in x),
                       tuple(tuple(v*11 for v in row) for row in x)]:
            alt=blind.primary(change,True)
            check(alt==blind.independent(change))
            check(all(alt[k]==z[k] for k in ('p432','b54','w','edges')))
        return z
    a=test([(6,6,0),(4,4,5),(1,0,7),(0,1,0)])
    check(a['r']==['12','13','8','1'] and a['p432']==[288,240,0,0])
    check(a['w']['P']==(0,) and a['w']['R']==(1,))
    for j,y in enumerate([1,-1,0,0]):
        check(measure.credit(a['w']['P'],j)-measure.credit(a['w']['R'],j)==y)
    b=test([(6,3,6),(4,1,7),(6,8,0),(3,3,3)])
    check(b['p432']==[174,0,180,0] and b['b54']==[43,24,43,10])
    check(b['w']['P']==(2,) and b['w']['B']==b['w']['R']==(0,))
    c=test([(-1,-1,-1)]*4)
    check(c['p432']==[108]*4 and c['b54']==[27]*4 and all(win==(0,1,2,3) for win in c['w'].values()))
    d=test([(1,0,2),(1,0,2),(0,0,1),(-2,0,-3)])
    check(d['w']['P']==(0,1) and d['w']['Q']==(0,1,2,3) and (0,1) not in d['edges'])
    e=test([(1,1,1),(0,1,1),(0,1,0),(0,0,0)])
    check(e['w']['R']==e['w']['P']==(0,) and len(e['edges'])==6)
    f=test([(6,1,0),(2,1,5),(1,0,4),(0,0,0)])
    check(f['p432'][:2]==[288,288] and f['w']['P']==(1,))
    g=test([('1e-18',0,0),(0,0,0),(0,0,0),(0,0,0)])
    check(g['w']['P']==g['w']['R']==(0,))
    tiny=tuple((D(z),D(0),D(0)) for z in ['1e-90','0','0','0'])
    check(blind.primary(tiny,True)==blind.independent(tiny))
    mock='<|im_start|>user\nu  v<|im_end|>\n<|im_start|>assistant\n'
    text=mock+'<think>\n\n</think>\n\na<|im_end|>'
    check(source.split(text,'Q')[1:3]==('u  v','a'))
    check(source.split(mock+'a<|im_end|><|endoftext|>','W')[2]=='a')
    rejects(source.split,mock+'a<|im_end|>','Q')
    rejects(source.split,mock+'a<|im_end|>','W')
    sysmsg='<|im_start|>system\nconstant<|im_end|>\n'
    check(source.split(sysmsg+text,'Q')[3]=='constant')
    rejects(source.identify,dict(subset='Math',text=[text]*3+[sysmsg+text]),'Q')
    for x in [b'{"v":1,"v":2}',b'NaN',b'Infinity']:
        rejects(source.read,x)
    raw=b'{"id":[1,2],"scores":[[1,2,3,4],null],"subset":["Focus","Ties"],"num_correct":[1,null],"results":[0,null],"model":"toy","text":[["[,]",2,3,4],null]}'
    check(list(source.columns(raw)[1])==[0])
    rejects(source.columns,raw.replace(b'[1,2]',b'[1]'))
    a1=(('Focus','p',tuple('abcd')),0,0)
    a2=(('Focus','p',tuple('abdc')),0,1)
    for other in [False,True]:
        rejects(source.join,[[a1],[a2],[a1]],other)
        check(source.join([[a1,a2],[a2,a1],[a1,a2]],other)[0]==(a1,a1,a1))
    rows=[]
    for j,x in [(0,1),(0,-1),(1,0)]:
        v={'P':F(x+1,2),'R':F(1-x,2)}
        rows.append(dict(cluster=j,s=v,t=v))
    m=measure.pair(rows,'P','R')
    check(m['se']==0 and m['row_se']>0 and m['G']==2 and m['gain']==m['loss']==1)
    check(measure.check_pair(rows,m)<1e-8)
    rejects(measure.pair,rows[:2],'P','R')
    for args,stage in [((1,1,1,3,True),5),((F(99,100),0,0,0,False),2),((1,F(99,100),1,0,False),3),
                       ((1,1,0,3,True),3),((1,1,1,2,True),4),((1,1,1,3,False),4)]:
        check(measure.gate(*args)==stage)
    print(count,'synthetic PASS')

if __name__=='__main__':
    run()
