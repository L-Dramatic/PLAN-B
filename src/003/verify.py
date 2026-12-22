"""Second numeric implementation. ZIP and ordered paid indices only for predictions."""
import csv
import json
from fractions import Fraction as Q
from collections import Counter,defaultdict
from math import factorial
from store import B,P,check,guard,save,seal,now
from original import rebuild
from second import assess
from alternate import Independent,brute


def verify():
    guard('main')
    start = now()
    pools,_ = rebuild()
    engine = Independent()
    with (P/'pool.csv').open() as f:
        full = list(csv.DictReader(f))
    check(len(full)==len(pools),'pool count')
    for r in full:
        g,items,_ = pools[r['qid']]
        n = len(items)
        good = match = total = 0
        for x,y,a,b in items.values():
            good += (x==g)+(y==g)
            match += int(x==y==g)
            total += int(x==y)
        check([Q(r[k]) for k in ['n','agree','cg','dg','L','C']]==
              [n,total,good,match,Q(good,n*2),Q(good+6*match,n*2+total*6)],'pool shares',r['qid'])
    small = defaultdict(list)
    sums = defaultdict(Counter)
    with (B/'trace.jsonl').open(encoding='utf8') as f,(P/'main.jsonl').open(encoding='utf8') as first, (
            P/'independent.jsonl').open('x',encoding='utf8') as out:
        for line in f:
            t = json.loads(line)
            q,j = t['row']['qid'],t['row']['trial']
            g,pool,_ = pools[q]
            budget = 250000
            pairs = []
            a = b = 0
            for i in t['paid']:
                x,y,u,v = pool[i]
                pairs.append((x,y))
                budget -= u+v
                a += u
                b += v
                check(budget>=0,'overspend',q,j)
            if t['overflow'] is not None:
                i,price = t['overflow']
                check(sum(pool[i][-2:])==price>budget,'cutoff',q,j)
            row,extra = assess(pairs,g,engine)
            category = row['category']
            case = category if category!='unchanged' else (
                'none' if not pairs else 'both_ok' if row['L_F'] else 'wrong_same')
            distinct = len(Counter(t['paid']))
            row.update(qid=q,trial=j,parent_cost=a,regen_cost=b,cost=250000-budget,
                       unique_slots=distinct,repeated=int(distinct!=len(pairs)),case=case)
            print(json.dumps(dict(row=row,**extra),default=str),file=out)
            compare = json.loads(next(first))
            z = {k:str(v) if type(v)==Q else v for k,v in row.items()}
            check(z==compare['row'] and all(extra[k]==compare[k] for k in ['scores','tops','labels']),
                  'dual result',q,j,z,compare)
            mh = Counter()
            ff = 0
            for size,earlier,count in compare['hist']:
                mh[size] += count
                if not earlier:
                    ff += count
            check(mh==Counter(extra['u_counts']) and ff==sum(extra['f_counts'].values()),
                  'permutation counts',q,j)
            for tie in ['U','F']:
                for l,r in [('C','E'),('C','RND'),('C','L'),('E','L')]:
                    left,right = row[l+'_'+tie],row[r+'_'+tie]
                    d = left-right
                    group = sums['/'.join([q,tie,l+'-'+r])]
                    group.update(left=left,right=right,positive=max(d,0),negative=min(d,0),net=d)
            if len(pairs)<=7:
                small[len(pairs)].append((q,j,pairs,g,row['RND_U'],row['RND_F']))
        check(not first.readline(),'extra main')
    enumerated = []
    for n in sorted(small):
        for q,j,pairs,g,u,f in sorted(small[n])[:5]:
            expected = brute([x for x,y in pairs],[y for x,y in pairs]).get(g,(0,0,0)) if n else (0,0,0)
            check((u,f)==expected[:2],'real enumeration',q,j)
            enumerated.append(dict(qid=q,trial=j,n=n,permutations=factorial(n),error=0))
    save(P/'sums.json',sums)
    save(P/'verification.json',dict(start=start,end=now(),calls=engine.calls,seconds=engine.seconds,
                                    available={n:len(v) for n,v in small.items()},enumerated=enumerated))
    seal('independent',[P/k for k in ['independent.jsonl','verification.json','sums.json','main.lock.json']])
    print(engine.calls,engine.seconds,len(enumerated))


if __name__=='__main__':
    verify()
