"""Independent offline paths, old locked slot receipts and compact interval audit."""
from store import *
from collections import Counter
from offline import solve
from audit import audit
import gzip


def inspect(z,o,q,labels,lengths,old,new,x,y,stats):
    n,w = o['n'],o['W']
    assert n==int(x['n'])==int(y['n']) and w==int(x['W'])==int(y['W'])
    peak = audit(z,o,q,labels,lengths)
    assert o['winner']==old['S0']['winner'] and old['S0']['returned']==z['necessary']
    V,X,Z = z['V'],z['X'],z['Z']
    assert q['ends']==new['Q1']['ends'][:n]
    for source,table,names in ((old,x,['G','R']),(new,y,['Q1','D_Q1'])):
        for k in names:
            a = source[k]
            assert a['n']==n and a['winner']==z['winner'] and a['returned'][:n]==z['necessary']
            assert a['cost'][:n]==lengths[:n] and a['work']==w+int(table[k+'_X'])
            assert max(a['ends'][:n])==a['V']==int(table[k+'_V'])
            assert 4*a['V']+a['work']==int(table[k+'_Z'])
    assert q['V']==int(y['Q1_V']) and q['X']==int(y['Q1_X'])
    assert q['Z']==int(y['Q1_Z'])
    chain = [q['ends'],o['ends'],old['R']['ends'][:n],old['G']['ends'][:n]]
    gap = max([0]+[u-v for a,b in zip(chain,chain[1:]) for u,v in zip(a,b,strict=True)])
    assert not gap and q['V']<=V<=int(x['R_V'])<=int(x['G_V'])
    gz = int(x['G_Z'])
    loss = max(0,41*max(0,Z-gz)-gz)
    issued = len(z['starts'])
    cancelled = z['ends'].count(None)
    unused = issued-n-cancelled
    paid = sum(u for t,u in zip(z['ends'],z['progress']) if t is None)
    waste = sum(u for t,u in zip(z['ends'][n:],z['progress'][n:]) if t is not None)
    assert not loss and X==paid+waste and Z==4*V+w+X
    assert issued<=n+1 and unused>=0 and peak<=4 and V==sum(z['tau'])
    stats.update(rows=1,slots=n,intervals=len(z['intervals']),issued=issued,
                 cancelled=cancelled,unused=unused,paid=paid,waste=waste)
    return dict(n=n,W=w,K_V=V,K_X=X,K_Z=Z,**{'tau'+str(j):v for j,v in enumerate(z['tau'],1)},
        issued=issued,finished=issued-cancelled,cancelled=cancelled,unused=unused,cancel_work=paid,
        waste=waste,peak=peak,necessary=1,winner=1,matched=1,over=max(0,20*X-w),dominance=gap,loss_bound=loss)


if __name__=='__main__':
    guard('schedule')
    (P/'repeat').mkdir()
    summary,files = {},[]
    for c in CELLS:
        pool = {r['qid']:(i,r) for i,r in enumerate(read(OLD/(c+'.pool')))}
        perm = (OLD/(c+'.bin')).read_bytes()
        stats = Counter()
        for b,name in blocks(c):
            budget()
            prior = records(LAST/'repeat'/(name+'.csv'))
            pilot = records(REF/'repeat'/(name+'.csv'))
            path = P/'repeat'/(name+'.csv')
            receipt = P/(name+'.audit.gz')
            rows = []
            with gzip.open(P/(name+'.gz')) as main,gzip.open(PREV/(name+'.gz')) as old,gzip.open(LOG/(name+'.gz')) as new,gzip.open(receipt,'xt',compresslevel=2) as out:
                for line,l12,l13,x,y in zip(main,old,new,prior,pilot,strict=True):
                    key,idx,z = json.loads(line)
                    o = q = None
                    try:
                        ka,ia,a = json.loads(l12)
                        kb,ib,d = json.loads(l13)
                        assert key==ka==kb and idx==ia==ib
                        assert all(x[k]==y[k]==str(v) for k,v in zip(KEY,key))
                        _,uid,seed,side = key
                        j,obj = pool[uid]
                        offset = (30*seed+j)*128+32*(side=='B')
                        assert bytes(idx)==perm[offset:offset+32]
                        codes = dict.fromkeys(obj['answers'])
                        values = {v:i for i,v in enumerate(codes)}
                        labels = [values[obj['answers'][i]] for i in idx]
                        lengths = [obj['d'][i] for i in idx]
                        o = solve(labels,lengths)
                        q = solve(labels,lengths,True)
                        row = dict(zip(KEY,key))
                        row.update(inspect(z,o,q,labels,lengths,a,d,x,y,stats))
                        rows.append(row)
                        logs = [hashlib.sha256(v).hexdigest() for v in (line,l12,l13)]
                        out.write(json.dumps([key,logs,o,q,a['R']['ends'][:o['n']],a['G']['ends'][:o['n']]],separators=(',',':'))+'\n')
                    except Exception:
                        check(False,'first offline conflict',key,o,q)
            assert len(rows)==1500
            write(path,rows)
            files.extend([path,receipt])
        summary[c] = stats
        print('matched',c,now(),flush=True)
    save(P/'verified.json',summary)
    seal('verify',files+[P/'verified.json'])
