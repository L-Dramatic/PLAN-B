from ledger import *
from rebuild import rebuild


if __name__=='__main__':
    guard('sensitivity')
    result = rebuild(P)
    save(P/'public.json',{k:len(v) for k,v in result.items()})
    seal('public',[P/'public.json'],'sensitivity')
    guard('public')
    files = []
    for k in ['ledger',*result]:
        f = P/(k+'.csv')
        put(R/f.name,f.read_bytes())
        assert digest(R/f.name)==digest(f)
        files.append(f)
    seal('release',files,'public')
