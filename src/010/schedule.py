"""Private scheduling. This stage cannot read historical predictions or correctness."""
from store import *
from heap_engine import run
import gzip
from collections import Counter


def invariants(runs,tag):
    s = runs['S0']
    n = s['n']
    prev = s
    for m in MODES:
        r = runs[m]
        ok = (r['n']==n and r['winner']==s['winner'] and 1<=r['peak']<=4 and
              len(r['consumed'])==n and r['W']<=4*r['T'] and r['issued']<=32 and
              r['T']>=max(r['cost'][:n]) and r['T']<=prev['T'] and
              r['starts']==sorted(r['starts']) and
              all(r['starts'][i]<=prev['starts'][i] for i in range(n)))
        if m!='Q':
            ok = ok and (r['issued']==r['finished']==n and not r['cancelled'] and r['W']==s['W'])
            if m!='S0':
                ok = ok and r['certified']==n
        else:
            ok = ok and r['issued']>=r['finished']>=n and r['W']>=s['W']
        check(ok,'first scheduling conflict',tag,m,runs if not ok else None)
        prev = r


if __name__=='__main__':
    cfg = guard('tests')
    items,order = inputs()
    check(Counter(r['fold'] for r in items)=={i:40 for i in range(5)},'fold membership')
    check(all(len(x['answers'])==len(x['fees'])==128 and all(isinstance(v,str) for v in x['answers'])
              and all(type(n)==int and n>=0 for n in x['fees']) for x in items),'schema')
    for start in range(0,len(order),128):
        check(len(set(order[start:start+64]))==64 and max(order[start:start+64])<128,'order')
    save(P/'source.json',dict(history=cfg['history'],folds=5,keys=40000,at=now()))
    seal('input',[P/'source.json',P/'tests.lock.json'])
    logs = []
    for f,b,name in chunks():
        path = P/(name+'.gz')
        with gzip.open(path,'xt',encoding='utf8',compresslevel=1) as log:
            for tag,item,seq in paths(items,order,f,b):
                lookup = source(item,seq)
                runs = {m:run(m,lookup) for m in MODES}
                invariants(runs,tag)
                log.write(json.dumps([tag,runs],separators=(',',':'))+'\n')
        logs.append(path)
        if b==3:
            print('Unlabelled fold',f,now(),flush=True)
    seal('schedule',logs+[P/'input.lock.json'])
