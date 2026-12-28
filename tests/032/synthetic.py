"""Fictitious pairs only. Standard library tests plus optional local component checks."""
import sys,random,tempfile,math
from pathlib import Path
sys.path.insert(0,'src/032')
from project import order,project,ALL
from prepare import screen,slots,anonymize
from views import wrap,render,independent,tokenizer,Boundary,normalize
from metrics import *
from independent import reconstruct
from evaluate import analyze

def toy(i):
    return dict(zip(ALL,[i,'toy '+str(i)]+[s+str(i) for s in 'abcdef']))

def hexes(t,base=0):
    return [float(x).hex() for v in t for x in (base+v,base)]

def test():
    checks=0
    def ok(x):
        nonlocal checks
        assert x
        checks+=1
    group=[toy(2),toy(3)]
    ok(normalize(' e\u0301\r\nT t ')=='é\nT t')
    ok(set(order([2,1,8,7,7,3],['p',' p ','u','u','u','v'],1,2))=={3,5})
    ok(slots(group,0)[8]==('c3','toy 2','a2') and slots(group,1)[15]==('f2','toy 3','b3'))
    ok(slots(group,1)[:8]==slots([dict(z,id=8,category='x',profile='forbidden') for z in group],1)[:8])
    ok(wrap('a','b')=='Answer the request below in a way that best fits the following criterion or user situation.\n\na\n\nRequest:\nb')
    fake=lambda u,y:[0]*1536
    seen=set()
    ok(screen(group,seen,fake)[0]=='ok')
    ok(screen(group,seen,fake)[0]=='repeated_pair')
    ok(screen([toy(2),dict(toy(3),response_a='b2',response_b='a2')],set(),fake)[0]=='repeated_pair')
    for key,v,reason in [('response_b','a3','same_answer'),('prompt',' ','empty'),
                         ('scenario_y','e3','within_context'),('criteria_x','c2','cross_context')]:
        ok(screen([toy(2),dict(toy(3),**{key:v})],set(),fake)[0]==reason)
    seen=set()
    ok(screen(group,seen,lambda u,y:[0]*(1537 if y=='a3' and 'f2' in u else 1))[0]=='length' and not seen)
    ok(screen([toy(4),toy(5)],seen,fake)[0]=='ok')
    cases=[(3,-1,2,-2),(4,1,3,2),(5,3,2,1),(1,2,4,-1),(1,0,2,0),(3,1,1,-1),(0,0,0,0),(-1,-7,-1,-6)]
    for d,s in zip(cases,'HWXFWXFW'):
        v=main_record(hexes(d))
        ok(v['state']==s and v==reconstruct(hexes(d)))
        ok(v==main_record(hexes(d,7)))
        ok(main_record(hexes([-d[1],-d[0],-d[3],-d[2]]))['state']==s)
        success=True
        for factors in product([F(1,2),F(2)],repeat=4):
            scaled=[a*b for a,b in zip(d,factors)]
            ok(all((x>0)==(y>0) and (x<0)==(y<0) for x,y in zip(d,scaled)))
            success &= max(scaled[1::2])<min(scaled[::2])
        ok(success==(v['scaled_U']>v['scaled_L']))
    ok(stop(10,1,1,1)==4 and stop(10,0,1,1)==2 and stop(9,3,1,1)==2)
    ok(stop(10,1,0,1)==3 and stop(10,1,2,0)==3)
    ok(classify(list(map(F,[1,0,2,-1])))['near'])
    rng=random.Random(32032)
    maps=[]
    scores=[]
    for i in range(8):
        x=1 if i<2 else 0
        plain=hexes(cases[x])+hexes(cases[1-x])
        seq,inv,anon=anonymize(plain,rng)
        ok([anon[j] for j in inv]==plain and all(inv[k]==j for j,k in enumerate(seq)))
        scores.extend(anon)
        maps.append(dict(key=i,group=i//2,order=seq,inverse=inv,answer=[i,3],total=[1,1]))
    primary,other,tables,err,totals=analyze(scores,maps)
    w=tables['summary'][0]
    ok(primary==other and w['sum_v']==-2 and w['sum_v2']==4 and err<=1e-8)
    ok(w['se']==50 and abs(w['se']-100*sqrt(6/56))>1)
    ok(tables['transition'][0]['W']==6 and tables['transition'][1]['H']==2)
    print(checks,'synthetic PASS')

def parquet():
    import pyarrow as pa,pyarrow.parquet as pq
    rows=[dict(toy(i),profile='excluded') for i in range(6)]
    rows[4]['prompt']=rows[0]['prompt']
    with tempfile.TemporaryDirectory(dir='.private/032') as root:
        f=Path(root)/'toy.parquet'
        pq.write_table(pa.Table.from_pylist(rows),f)
        content=project(f,6,1,4)
        assert all(set(x)==set(ALL) for x in content)
        assert {r['id'] for r in content}=={1,2,3,5}
    print('Parquet projection PASS',pa.__version__,sys.version.split()[0])

def template():
    t=tokenizer()
    group=[toy(10),dict(toy(11),response_b='\nNative LF')]
    result,views=screen(group,set(),lambda u,y:render(t,u,y))
    assert result=='ok'
    from prepare import reconstruct as rebuild
    for j in range(2):
        assert views[j]==rebuild(t,group,j)
    assert screen([toy(1),dict(toy(2),response_a='a<|im_start|>')],set(),lambda u,y:render(t,u,y))[0]=='boundary'
    print('Native template, all 32 slots PASS')

if __name__=='__main__':
    {'basic':test,'parquet':parquet,'template':template}[sys.argv[1] if len(sys.argv)>1 else 'basic']()
