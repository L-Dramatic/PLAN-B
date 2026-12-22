"""Locked trial replay. No sampling."""
import json
from collections import Counter
from fractions import Fraction as Q
from methods import evaluate, deterministic
from exact import Exact
from store import B,P,check,read,guard,save,seal,now,table


def main():
    guard('audit')
    start = now()
    slots = read(B/'slots.json')
    pools = []
    for q,item in sorted(slots.items()):
        g = item['gold']
        pairs = [v[:2] for v in item['pool'].values()]
        labels,p,r,d,scores,_ = deterministic(pairs)
        pools.append(dict(qid=q,n=len(pairs),agree=sum(d.values()),cg=p[g]+r[g],dg=d[g],
                          L=Q(scores['L'].get(g,0),2*len(pairs)),
                          C=Q(scores['C'].get(g,0),sum(scores['C'].values()))))
    table(P/'pool.csv',pools)
    engine = Exact()
    cats = Counter()
    with (B/'trace.jsonl').open(encoding='utf8') as trace,(P/'main.jsonl').open('x',encoding='utf8') as out:
        for line in trace:
            t = json.loads(line)
            old,paid = t['row'],t['paid']
            q,j = old['qid'],old['trial']
            pool = slots[q]['pool']
            units = [pool[str(i)] for i in paid]
            z,private = evaluate([v[:2] for v in units],slots[q]['gold'],engine)
            row = dict(qid=q,trial=j,**z,unique_slots=len(set(paid)),repeated=int(len(set(paid))<len(paid)),
                       parent_cost=sum(v[2] for v in units),regen_cost=sum(v[3] for v in units),
                       cost=old['cost'],case=old['case'])
            check(all(0<=v<=1 for k,v in row.items() if k.endswith(('_U','_F'))),'bounds',q,j)
            check(z['category']==(old['case'] if old['switch'] else 'unchanged') and
                  all(z[m+'_F']==old[m+'_ok'] for m in 'LC'),'002 class',q,j)
            if z['J']!='NA':
                check(z['J']>=0 and z['MC']==z['cg']+6*z['dg']-z['cw']-6*z['dw'],'identity',q,j)
                for m in 'LC':
                    margin = z['M'+m]
                    check(z[m+'_in']==int(margin>=0) and
                          (margin<0 or (z[m+'_top']>1)==(margin==0)),'tie',q,j)
            if row['category']=='H':
                check(z['dw']>z['dg'],'loss',q,j)
            if row['category']=='G':
                check(z['dg']>z['db'],'gain',q,j)
            cats[z['category']] += 1
            print(json.dumps(dict(row=row,**private),default=str),file=out)
    check(cats==dict(G=49,H=39,wrong_diff=209,unchanged=14703),'class counts',cats)
    save(P/'main.json',dict(start=start,finish=now(),categories=cats,calls=engine.calls,seconds=engine.seconds))
    seal('main',[P/s for s in ('main.jsonl','pool.csv','main.json','audit.lock.json')])
    print(cats,engine.calls,engine.seconds)


if __name__=='__main__':
    main()
