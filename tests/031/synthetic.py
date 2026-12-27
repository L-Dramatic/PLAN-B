"""Fictitious numbers only. No private readers imported."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path('src/031')))
import primary as p
import audit
from fractions import Fraction as F

def test():
    count=0
    def ok(x):
        nonlocal count
        assert x
        count+=1
    def rejects(fn,*a):
        try:
            fn(*a)
        except AssertionError:
            ok(True)
        else:
            raise AssertionError('expected rejection')
    rows=[[(1,3,6),(1,4,0),(3,1,3)],[(5,6,1),(5,2,1)],[(0,1,0),(2,2,2),(3,4,7)]]
    rows=[[(l,F(a),F(g)) for l,a,g in group] for group in rows]
    m=[]
    rec=[]
    for q,row in enumerate(rows):
        perm=[1,0] if len(row)==2 else [2,0,1]
        m.append(dict(ids=list(range(len(row))),original_lengths=[r[0] for r in row],order=perm,
                      inverse=[perm.index(i) for i in range(len(row))],start=len(rec),labels='ignore'))
        for i in perm:
            rec.extend([dict(logit=float(v).hex()) for v in row[i][1:]]+[{},{}])
    for engine in [p,audit]:
        ok(engine.restore(m,rec)==rows)
        ok(engine.restore([dict(q,labels='changed') for q in m],rec)==rows)
        rejects(engine.restore,[dict(q,inverse=[0]*len(q['ids'])) for q in m],rec)
    full=p.predict(rows)
    ok(full==audit.predict(rows))
    ok(full[0]['t']==[F(3,2),F(3,2),F(6)])
    ok(full[1]['t']==[1,1])
    ok(p.penalties([(2,F(0),F(6)),(2,F(0),F(0))])==[3,3])
    ok(full[2]['beta']<0)
    for row in full[:2]:
        first,other=row['values'][:2]
        ok(all(first[k]-other[k]==first['A']-other['A'] for k in 'BD'))
    for engine in (p,audit):
        x=engine.predict(rows[:2])[0]
        ok(x['zero'] and x['beta']==0)
        ok(engine.predict([rows[0],rows[1],[(l,-a,g) for l,a,g in rows[2]]])[2]['beta']==full[2]['beta'])
        ok(engine.predict([rows[0],rows[1],[(l,a,g+100) for l,a,g in rows[2]]])[2]['beta']==full[2]['beta'])
    ok(p.h(0)==F(1,2))
    ok(p.movement(-1,-2,1,4)==p.movement(1,2,4,1)=='S')
    ok(p.movement(1,2,2,2)=='T' and p.movement(1,2,1,3)=='L')
    ok(p.movement(2,-3,1,2)=='-')
    row=rows[2]
    def evaluate(pairs):
        return p.evaluate(row,full[2],pairs)
    for bad in [[],[(0,1),(0,1)],[(0,1),(1,0)],[(0,0)],[(0,3)]]:
        rejects(evaluate,bad)
    f=evaluate([(0,1)])[0]
    b=evaluate([(1,0)])[0]
    ok(f['d']==1 and b['d']==-1 and f['move']==b['move']=='S')
    def edge(g,i,j):
        u,v=g[i],g[j]
        a=u[1]-v[1]
        w=u[2]-v[2]
        margins=dict(A=a,G=w,C=a-w)
        c={k:int(x>0) for k,x in margins.items()}
        return dict(pair=(i,j),margins=margins,credit=c,second=c,
                    length='shorter' if u[0]<v[0] else 'longer' if u[0]>v[0] else 'same')
    pairs=[[(0,1)],[(0,1),(2,1)]]
    first=[evaluate(g) for g in pairs]
    second=[audit.evaluate(row,full[2],[edge(row,i,j) for i,j in g]) for g in pairs]
    ok(first==second)
    for bad in [[(0,1),(0,1)],[(0,1),(1,0)]]:
        rejects(audit.evaluate,row,full[2],[edge(row,i,j) for i,j in bad])
    qs=p.stats(first)
    ok(qs==audit.recount(second))
    ok(qs[1]['net']['S']==0)
    for key in p.PAIRS:
        result=p.compare(qs,first,key)
        ok(audit.check_comparison(second,result)<=1e-8)
    ok(result['delta']==50 and result['se']==50)
    n,r=p.matched(qs)
    ok(n==1 and r['CA'][2]==0 and r['CA'][3]==-1)
    audit.check_matched(second,n,r)
    print(count,'synthetic PASS')

if __name__=='__main__':
    test()
