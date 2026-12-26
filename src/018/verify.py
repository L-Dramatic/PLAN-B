"""Compare entire marked tables and all credits before any optimization."""
from ledger import *
import count,alternate
from domain import read17,domain,H
from collections import Counter
from fractions import Fraction as F
from tables import csv_bytes,validate


def verify():
    guard('scores')
    ws,win = load('policy.bin')
    assert (ws,win)==domain()
    blind = load('blind.bin')
    data = load('scores.bin')
    zids = {z:i for i,z in enumerate(win)}
    sums = Counter()
    old = {(r['target'],r['qid'],int(r['sid'])):(int(r['correct840']),int(r['safe840']))
           for r in read17('scores') if int(r['sid']) in ws}
    prior = {r['qid']:r for r in read17('questions')}
    other = {}
    for q,(raw,gold) in load('original.bin').items():
        c = prior[q]['target']
        for (a,safe),b in blind[q].items():
            key = c,q,a,safe
            full,marked,scores = alternate.solve(raw,gold,a,safe,ws)
            assert full=={z:v[0] for z,v in b.items()}
            assert (marked,scores)==data[key]
            other[key] = scores
            if a=='S':
                for (z,g),m in marked.items():
                    sums[c,zids[z],*g,safe] += m
                coverage = sum(m for (z,g),m in marked.items() if any(g))
                assert coverage==int(prior[q]['safe_hit' if safe else 'hit'])
                assert sum(marked.values())==int(prior[q]['safe' if safe else 'D'])
                for i in ws:
                    assert sum(scores[h,i][1] for h in H)==old[c,q,i][safe]
    assert len(other)==240 and len(old)==1500
    ref = {(v['target'],int(v['zid']),int(v['g4']),int(v['g1']),k):int(v[col])
           for v in read17('marked') for k,col in enumerate(('mass','safe'))}
    assert len(ref)==1696 and not (sums.keys()-ref.keys()) and all(sums[k]==v for k,v in ref.items())
    rows = []
    for q in sorted(blind):
        c = prior[q]['target']
        for a in 'RS':
            D = count.D[a]
            work = count.moments(blind[q][a,False])
            safe_work = count.moments(blind[q][a,True])
            assert F(sum(t[1] for t in work.values()),D)==F(prior[q]['work4'])
            assert F(sum(t[2] for t in work.values()),D)==F(prior[q]['work4' if a=='R' else 'work1'])
            for h in H:
                n,u,v = work[h]
                for i,w in ws.items():
                    o,y,plus,minus,first,new,miss = other[c,q,a,False][h,i]
                    p,b = other[c,q,a,True][h,i][:2]
                    rows.append(dict(qid=q,target=c,h=h,action=a,sid=i,w=w,D=D,mass=n,first_work=u,extra=v,
                          stop=o,correct=y,delta=y-o,plus=plus,minus=minus,hit=first,new=new,miss=miss,
                          safe=safe_work[h][0],safe_stop=p,safe_correct=b,clean=b-p))
    validate(rows,ws)
    dump(P/'cross.bin',other)
    put(P/'ledger.csv',csv_bytes(rows))
    seal('verified',[P/'cross.bin',P/'ledger.csv'],'scores')


if __name__=='__main__':
    verify()
