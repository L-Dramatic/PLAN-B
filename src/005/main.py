"""Seal fee-defined subsets before any trial scoring, then archive WR and NR."""
import gzip,json,csv,re
from store import B,P,D,MAP,MODELS,guard,check,save,read,seal,now,public004
from primary import run_one
from stats import summarize,judge


def prepare():
    records = read(B/'admission.json')
    mapping = read(MAP)
    ids = {k:q for q,k in mapping}
    check(len(mapping)==len(ids)==len(set(ids.values()))==30 and
          all(type(k)==int and re.fullmatch('[0-9a-f]{16}',q) for k,q in ids.items()),'identity')
    with (D/'pool.csv').open() as f:
        old = {(r['model'],r['qid']):r for r in csv.DictReader(f)}
    origins = {}
    pools = {}
    for model in MODELS:
        pools[model] = {}
        check(set(records[model])==set(map(str,ids)),'admission keys')
        for j,k in enumerate(sorted(ids)):
            q = ids[k]
            g,left,right,features,reason = records[model][str(k)]
            V,W = [{int(i):val for i,val in x.items()} for x in (left,right)]
            check(type(g)==str and g==records['M14'][str(k)][0] and W.keys()<=V.keys() and W,'pool')
            check(all(str(v)==old[model,q][s] for s,v in features.items()),'004 public pools',model,q)
            A = sum(V[i][1] for i in W)
            H = A+sum(x[1] for x in W.values())
            pools[model][q] = dict(V=len(V),W=len(W),A=A,H=H,Qstar=int(A>250000),
                                    I_exhaust=int(A<=250000),G_exhaust=int(H<=250000))
            origins[model,q] = j,g,V,W
        check([sum(x[s] for x in pools[model].values()) for s in ['V','W']]==
              ([1920,1920] if model=='M14' else [3839,3838]),'pool totals')
    save(P/'pool.json',pools)
    seal('pool',[P/'pool.json'])
    return origins,pools


def main():
    guard('tests')
    start = now()
    src,pools = prepare()
    paths = [P/'pool.lock.json']
    stats,decision = {},{}
    for m,model in enumerate(MODELS):
        stats[model] = {}
        for idx,q in enumerate(sorted(pools[model])):
            if idx%10==0:
                anchors = public004(model,idx//10+1)
            j,g,V,W = src[model,q]
            f = P/f'{model}-{q}.gz'
            paths.append(f)
            rows = []
            with gzip.open(B/f.name,'rt',encoding='utf8') as old,gzip.open(
                    f,'xt',encoding='utf8',compresslevel=1) as out:
                for t in range(1,2001):
                    trial = json.loads(next(old))
                    z = run_one(trial,V,W,g,40000000+m*1000000+j*10000+t,anchors[q,t],pools[model][q])
                    rows.append((z['WR']['row'],z['NR']['row']))
                    out.write(json.dumps(z,separators=(',',':'))+'\n')
                check(not old.readline(),'WR count')
            stats[model][q] = summarize(rows)
        star = [q for q,d in pools[model].items() if d['Qstar']]
        decision[model] = judge(stats[model],star)
        print(model,'60000 keys',now(),flush=True)
    save(P/'main.json',dict(start=start,end=now(),stats=stats,decision=decision))
    seal('main',paths+[P/'main.json'])


if __name__=='__main__':
    main()
