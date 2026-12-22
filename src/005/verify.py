"""Read independent archives and the four ZIP members after the main seal."""
import gzip,json,csv
from store import B,P,D,MAP,MODELS,read,save,now,check,guard,seal
from alternate import inputs,replay
from independent import independent_stats,verdict


def verify():
    cfg = guard('tests','pool','main')
    start = now()
    raw = inputs(cfg['history']['members'])
    mapping = {k:q for q,k in read(MAP)}
    admission = read(B/'admission.json')
    pools = read(P/'pool.json')
    control = read(P/'main.json')
    with (D/'pool.csv').open() as f:
        old = {(x['model'],x['qid']):x for x in csv.DictReader(f)}
    stats,decision = {},{}
    paths = [P/'main.lock.json']
    for m,model in enumerate(MODELS):
        check(raw[model].keys()==mapping.keys(),'ind keys')
        stats[model] = {}
        subset = set()
        for j,(key,(g,v,w,n)) in enumerate(sorted(raw[model].items())):
            q = mapping[key]
            saved = admission[model][str(key)]
            check(g==saved[0]==raw['M14'][key][0] and v=={int(i):x for i,x in saved[1].items()}
                  and w=={int(i):x for i,x in saved[2].items()},'ind inputs',model,q)
            a = sum(fee for i,(x,fee) in v.items() if i in w)
            h = sum(v[k][1]+y[1] for k,y in w.items())
            check((a,h)==(pools[model][q]['A'],pools[model][q]['H']),'fee totals')
            if a>250000:
                subset.add(q)
            expected = [n,len(v),len(w),sum(x==g for x,c in v.values()),sum(v[i][0]==g for i in w),
                        sum(x==g for x,c in w.values()),sum(v[i][0]==x for i,(x,c) in w.items()),
                        sum(v[i][0]==g==x for i,(x,c) in w.items())]
            check(expected==[int(old[model,q][k]) for k in
                  'slots V W V_correct P_correct R_correct agree dg'.split()],'ind pool public')
            name = f'{model}-{q}.gz'
            file = P/('ind-'+name)
            paths.append(file)
            pairs = []
            with gzip.open(B/file.name,'rt',encoding='utf8') as source,gzip.open(
                    P/name,'rt',encoding='utf8') as first,gzip.open(file,'xt',encoding='utf8',compresslevel=1) as dst:
                for t in range(1,2001):
                    row = replay(json.loads(next(source)),v,w,g,m,j,t)
                    x = json.loads(next(first))
                    check(row==x and all(list(row[reg]['scores'][k])==list(x[reg]['scores'][k])
                          for reg in ['WR','NR'] for k in 'IPRL'),'dual mismatch',model,q,t,row,x)
                    pairs.append([row[r]['row'] for r in ('WR','NR')])
                    dst.write(json.dumps(row,separators=(',',':'))+'\n')
                check(not source.readline() and not first.readline(),'ind trial count')
            stats[model][q] = independent_stats(pairs)
            check(stats[model][q]==control['stats'][model][q],'ind statistics',model,q,stats[model][q])
        decision[model] = verdict(stats[model],subset)
        check(decision[model]==control['decision'][model],'ind verdict',model)
        print(model,'60000 keys verified',now(),flush=True)
    save(P/'second.json',dict(start=start,end=now(),stats=stats,decision=decision))
    seal('second',paths+[P/'second.json'])


if __name__=='__main__':
    verify()
