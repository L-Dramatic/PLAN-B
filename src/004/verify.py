"""Reconstruct both inputs and every draw. Archive independent exact scores."""
import gzip,json
from fractions import Fraction as F
import alternate
from recount import recompute,decision
from storage import B,P,MODELS,now,raw,read,save,guard,seal,history,require


def normalize(data):
    if isinstance(data,dict):
        return {k:normalize(v) for k,v in data.items()}
    if isinstance(data,list):
        return list(map(normalize,data))
    return F(data)


def verify():
    guard('tests','members','admission','main')
    start = now()
    by_key = {k:q for q,k in read(B/'mapping.json')}
    inputs = read(P/'admission.json')
    control = read(P/'primary.json')
    base = history()
    identity = {}
    results = {}
    verdict = {}
    paths = [P/'main.lock.json']
    for model in MODELS:
        data = alternate.parse(*raw(model))
        require(set(data)==set(by_key),'secondary keys')
        stats = {}
        for j,(key,(g,V,W,a,reasons)) in enumerate(sorted(data.items())):
            q = by_key[key]
            require(identity.setdefault(key,g)==g,'secondary across models')
            gold,left,right,info,original = inputs[model][str(key)]
            require([g,{str(i):x for i,x in V.items()},{str(i):x for i,x in W.items()},a,reasons]
                    ==[gold,left,right,info,original],'secondary admission',model,q,a,info)
            if model=='G20':
                require([len(W),a['agree'],a['P_correct']+a['R_correct'],a['dg']]==base[q],'historical')
            file = P/('ind-'+model+'-'+q+'.gz')
            paths.append(file)
            rows = []
            with gzip.open(P/(model+'-'+q+'.gz'),'rt',encoding='utf8') as f, gzip.open(
                    file,'xt',encoding='utf8',compresslevel=1) as out:
                for t in range(1,2001):
                    trial = alternate.replay(V,W,g,int(model=='G20'),j,t)
                    ref = json.loads(next(f))
                    require(trial==ref and all(list(d)==list(ref['scores'][m])
                            for m,d in trial['scores'].items()),'trial mismatch',model,q,t,trial,ref)
                    rows.append(trial['row'])
                    out.write(json.dumps(trial,separators=(',',':'))+'\n')
                require(not f.readline(),'trial count')
            stats[q] = recompute(rows)
            require(stats[q]==normalize(control['stats'][model][q]),'secondary rollup',model,q,stats[q])
        verdict[model] = decision(list(stats.values()))
        require(verdict[model]==control['verdict'][model],'secondary decision',model)
        results[model] = stats
        print(model,'60000 verified',now(),flush=True)
    save(P/'second.json',dict(start=start,end=now(),stats=results,verdict=verdict))
    seal('second',paths+[P/'second.json'])


if __name__=='__main__':
    verify()
