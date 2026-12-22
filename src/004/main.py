"""Admit both inputs, simulate once, then seal the full paired evidence."""
from storage import B,P,MODELS,now,raw,read,save,guard,seal,history,require
import primary
from metrics import summarize,judge
import gzip,json


def main():
    guard('tests','members')
    start = now()
    ids = {key:q for q,key in read(B/'mapping.json')}
    pools = {m:primary.admit(*raw(m)) for m in MODELS}
    first,second = pools.values()
    require(len(ids)==len(set(ids.values()))==30 and first.keys()==second.keys()==ids.keys(),'coverage')
    require(all(first[k][0]==second[k][0] for k in ids),'cross-model gold')
    ref = history()
    for k,(_,v,w,a,_) in second.items():
        require(ref[ids[k]]==[len(w),a['agree'],a['P_correct']+a['R_correct'],a['dg']],'003 pool')
    require([sum(len(r[i]) for r in second.values()) for i in (1,2)]==[3839,3838],'G20 sizes')
    save(P/'admission.json',pools)
    seal('admission',[P/'admission.json'])
    summary,verdict = {},{}
    paths = [P/'admission.lock.json']
    for m,model in enumerate(MODELS):
        summary[model] = {}
        for j,key in enumerate(sorted(ids)):
            q = ids[key]
            g,V,W,_,_ = pools[model][key]
            file = P/(model+'-'+q+'.gz')
            paths.append(file)
            rows = []
            with gzip.open(file,'xt',encoding='utf8',compresslevel=1) as out:
                for t in range(1,2001):
                    seed = 40000000+1000000*m+10000*j+t
                    trial = primary.score(V,W,g,seed)
                    rows.append(trial['row'])
                    out.write(json.dumps(trial,separators=(',',':'))+'\n')
            summary[model][q] = summarize(rows,j<2)
        verdict[model] = judge(list(summary[model].values()))
        print(model,'60000 complete',now(),flush=True)
    save(P/'primary.json',dict(start=start,end=now(),stats=summary,verdict=verdict))
    seal('main',paths+[P/'primary.json'])


if __name__=='__main__':
    main()
