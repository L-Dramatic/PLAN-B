# Reuses locked 012 settlement and data layout, with 013 stage guards.
"""Compare full event traces, then derive publishable counters from the scan."""
from collections import Counter
import gzip
from store import *
import alternate


def measure(m,a,s,g,segments,tot):
    n,w = s['n'],s['work']
    issued,finished = len(a['starts']),len(a['starts'])-a['ends'].count(None)
    used = a['work']
    x = used-w
    trace = a['events']
    assert n==a['n']==len(a['consumed']) and a['winner']==s['winner']
    assert a['cost'][:n]==s['cost'] and a['returned'][:n]==s['returned']
    assert a['V']==max(a['ends'][:n]) and issued>=finished>=n
    assert a['starts']==sorted(a['starts']) and all(v is not None for v in a['ends'][:n])
    assert x==sum(a['cost'][n:])>=0 and a['work']==sum(a['cost'])==sum(k*t for k,t in enumerate(a['tau'],1))
    assert sum(a['tau'])==a['V'] and a['V']>=max(s['cost'])
    z = sum((4+k)*t for k,t in enumerate(a['tau'],1))
    assert z==4*a['V']+used
    example = sum(k*t for k,t in zip((30,40,45,48),a['tau']))
    peak = max(len(e[10]) for e in trace)
    assert 1<=peak<=(1 if m=='S0' else 4)
    dt = [b-v for b,v in zip(g['ends'],a['ends'][:n],strict=True)]
    starts = [b-v for b,v in zip(g['starts'],a['starts'][:n],strict=True)]
    maxbad = 0
    frontier = 0
    confirmed = []
    promoted = previous = 0
    pauses = set()
    paused_promo = 0
    for step,e in enumerate(trace):
        t,arrivals,mask,h,c,E,S,U,B,L,busy,off,on,progress,visible,transfer,end,proof = e
        assert visible==(mask & ((1<<h)-1)) and c<=h and (1<<c)-1==visible&((1<<c)-1)
        assert E==sum(progress[:h]) and U==sum(progress[h:]) and 0<=U<=S
        assert len(busy)<=4 and (busy or end) and (not end or not busy)
        if m in 'GFR':
            assert h>=frontier and h<=n
            for j,k,v,b,u,ok in proof:
                assert j==frontier and k==(mask&((1<<j)-1)).bit_count() and u==j-k
                assert ok==(j<2 or not alternate.hit(v+u,b))
                frontier += ok
            assert frontier==h
            confirmed.extend([t]*(h-len(confirmed)))
        if m in ('F','R'):
            if transfer:
                assert transfer<=h
                promoted += progress[transfer-1]
                paused_promo += int(transfer in pauses)
            assert S-promoted==U and len(progress)<=h+1
            debt = S if m=='F' else U
            maxbad = max(maxbad,debt-B,U-E//20)
            if not end:
                assert B==(E//20 if arrivals or step==0 else previous) and L==B-debt
                if not arrivals and step:
                    assert off==[h+1] and not L
                if h+1 in busy:
                    assert L>0 and all(j in busy or mask>>(j-1)&1 for j in range(1,h+1))
            assert all(j==h+1 for j in off)
            pauses.update(off)
            previous = B
        tot['permits_checked'] += len(proof)
    if m in ('F','R'):
        assert issued<=n+1 and x==trace[-1][7]<=w//20 and trace[-1][5]==w and not maxbad
        assert promoted==sum(a['pre'][:n]) and trace[-1][6]==sum(a['pre'])==promoted+x
        assert m!='F' or sum(a['pre'])<=w//20
        assert all(max(confirmed[j],a['starts'][j])<=g['starts'][j] for j in range(n))
        assert min(dt)>=0 and min(starts)>=0 and a['V']<=g['V']
        assert 4*g['V']+w-z==4*(g['V']-a['V'])-x>=-x
        tot['necessary_pairs'] += n
    if m=='G':
        assert issued==n and not x
    tot['methods'] += 1
    tot['microsteps'] += len(trace)
    tot['intervals'] += len(segments)
    tot['slots'] += issued
    waste = sum(v for v,t in zip(a['cost'][n:],a['ends'][n:]) if t is not None)
    result = dict(V=a['V'],W=used,X=x,Z=z,T30=example,n=a['n'],same_stop=int(a['n']==n),
                  same_winner=int(a['winner']==s['winner']),issued=issued,finished=finished,
                  cancelled=issued-finished,unused=finished-n,waste=waste,cancel_work=x-waste,
                  peak=peak,simultaneous=sum(len(e[1])>1 for e in trace),
                  start_early=sum(v>0 for v in starts),finish_early=sum(v>0 for v in dt),
                  finish_late=sum(v<0 for v in dt),advance=sum(dt),gain5=4*g['V']+w-z,
                  loss5=max(0,z-4*g['V']-w))
    for j,v in enumerate(a['tau'],1):
        result['tau'+str(j)] = v
    if m in ('F','R'):
        result.update(S=sum(a['pre']),promoted=promoted,U=trace[-1][7],violation=maxbad,
                      pauses=sum(len(e[11]) for e in trace),resumes=sum(len(e[12]) for e in trace),
                      transfers=sum(e[15]>0 for e in trace),paused_promo=paused_promo,
                      isolated=sum(e[3]+1 in e[1] for e in trace))
    return {m+'_'+k:v for k,v in result.items()}



from mix import solve


if __name__=='__main__':
    import subprocess,sys
    guard('paired')
    subprocess.run([sys.executable,'-B','src/012/rebuild.py'],check=True)
    bycell = {}
    for cell in CELLS:
        totals = Counter()
        totals_by_key = Counter()
        stream_keys = set()
        data = {r['qid']:(j,r) for j,r in enumerate(read(OLD/(cell+'.pool')))}
        order = (OLD/(cell+'.bin')).read_bytes()
        for b,name in blocks(cell):
            earlier = records(PUB/'repeat'/(name+'.csv'))
            prior = records(LAST/'repeat'/(name+'.csv'))
            with gzip.open(PREV/(name+'.gz'),'rb') as stream,gzip.open(PREV/(name+'.interval.gz'),'rb') as proof:
                for line,interval,base,old in zip(stream,proof,earlier,prior,strict=True):
                    key,idx,rs = json.loads(line)
                    tag,digest,segments = json.loads(interval)
                    try:
                        assert digest==hashlib.sha256(line).hexdigest() and key==tag
                        c,q,seed,side = key
                        stream_keys.add(tuple(key))
                        j,obj = data[q]
                        at = 3840*seed+128*j+32*(side=='B')
                        assert cell==c and seed//25==b and bytes(idx)==order[at:at+32]
                        for k,val in zip(['cell','qid','seed','side'],key):
                            assert str(val)==old[k]==base[k]
                        s,g = rs['S0'],rs['G']
                        n = s['n']
                        assert s['returned']==[obj['votes'][i] for i in idx[:n]]
                        assert s['cost']==[obj['d'][i] for i in idx[:n]]
                        assert n==int(old['n'])==int(base['n']) and s['work']==int(old['W'])==int(base['W'])
                        assert g['V']==int(base['G_T']) and g['tau']==[int(base['G'+i]) for i in '1234']
                        assert all(g['n']==int(base['G_'+k]) for k in ('issued','finished','consumed','n'))
                        for m,a in rs.items():
                            fees,pre,tau = alternate.interval_totals(segments[m],len(a['cost']))
                            assert (fees,pre,tau)==(a['cost'],a['pre'],a['tau'])
                            fields = measure(m,a,s,g,segments[m],totals)
                            if m!='S0':
                                assert all(str(v)==old[k] for k,v in fields.items())
                                for k in ('_X','_Z'):
                                    totals_by_key[m+k] += fields[m+k]
                    except Exception:
                        check(False,'012 locked evidence',key)
        assert len(stream_keys)==6000
        bycell[cell] = dict(counts=totals,keys=len(stream_keys))
        z = totals_by_key
        out = solve(['G','F','Q'],{m:(z[m+'_X'],z[m+'_Z']) for m in 'GFQ'},z['R_X'])
        j0 = (out['Z']-z['R_Z'])/z['G_Z']
        row = next(r for r in records(LAST/'decision.csv') if r['cell']==cell)
        assert str(j0)==row['J'] and str(out['Z'])==row['B_Z'] and str(out['cost'])==row['B_X']
        if cell=='H4':
            check(str(j0)=='745346333278502/44348798703428767','J0 before any new trajectory')
        bycell[cell].update(J0=j0,mixture=out)
        print('Restored',cell,now(),flush=True)
    save(P/'restored.json',bycell)
    seal('restore',[P/'restored.json'])
