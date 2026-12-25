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


def verify(key,idx,rs,obj,old,tot):
    row = dict(zip(['cell','qid','seed','side'],key))
    assert all(str(v)==old[k] for k,v in row.items()) and old['verified']=='1'
    # Recode from exact strings, without using the primary label vector.
    labels = list(dict.fromkeys(obj['answers']))
    def draw(i):
        j = idx[i]
        return labels.index(obj['answers'][j]),obj['d'][j]
    audit = {}
    for m in MODES:
        a,intervals = alternate.run(m,draw)
        check(a==rs[m],'event or settlement mismatch',key,m,a if a!=rs[m] else None)
        audit[m] = intervals
        if m=='S0':
            s = a
            n,w = s['n'],s['work']
            assert n==int(old['n']) and w==int(old['W'])==s['V']
            used = [obj['answers'][j] for j in idx[:n]]
            row.update(n=n,W=w,ERR=used.count('ERR'),No=used.count('No'),empty=used.count(''))
            assert all(row[k]==int(old[k]) for k in ('ERR','No','empty'))
            row.update(P_V=int(old['P_T']),P_Z=4*int(old['P_T'])+w)
        if m=='G':
            g = a
            assert g['V']==int(old['G_T']) and g['work']==int(old['G_W'])
            assert g['tau']==[int(old['G'+str(i)]) for i in range(1,5)]
            assert all(int(old['G_'+k])==n for k in ('n','issued','finished','consumed'))
            assert int(old['G_cancelled'])==0
        out = measure(m,a,s,rs['G'],intervals,tot)
        if m!='S0':
            row.update(out)
    row.update(F_minus_R_Z=row['F_Z']-row['R_Z'],R_minus_F_X=row['R_X']-row['F_X'],
               verified=int(len(audit)==len(MODES)))
    tot['paired'] += 1
    return row,audit


if __name__=='__main__':
    guard('schedule')
    (P/'repeat').mkdir()
    files = []
    audit = {}
    for c in CELLS:
        pool = {r['qid']:(i,r) for i,r in enumerate(read(OLD/(c+'.pool')))}
        perm = (OLD/(c+'.bin')).read_bytes()
        tot = Counter()
        for b,name in blocks(c):
            path = P/'repeat'/(name+'.csv')
            proof = P/(name+'.interval.gz')
            prior = records(PUB/'repeat'/path.name)
            rows = []
            with gzip.open(P/(name+'.gz'),'rb') as stream,gzip.open(proof,'xt',compresslevel=1) as out:
                for raw,old in zip(stream,prior,strict=True):
                    key,idx,rs = json.loads(raw)
                    cell,q,seed,side = key
                    try:
                        j,obj = pool[q]
                        pos = 3840*seed+128*j+(32 if side=='B' else 0)
                        assert cell==c and seed//25==b and perm[pos:pos+32]==bytes(idx)
                        row,segments = verify(key,idx,rs,obj,old,tot)
                    except Exception:
                        check(False,'audit conflict',key,name)
                    out.write(json.dumps([key,hashlib.sha256(raw).hexdigest(),segments],separators=(',',':'))+'\n')
                    rows.append(row)
            assert len(rows)==1500
            write(path,rows)
            files.extend([path,proof])
        assert tot['paired']==6000 and tot['methods']==30000
        audit[c] = dict(tot)
        print('Cross-checked',c,now(),flush=True)
    save(P/'verified.json',audit)
    seal('verify',files+[P/'verified.json'])
