"""Independent scan with exact distance, audit every observation, grant and slot."""
import gzip
from collections import Counter
from fractions import Fraction as F
from store import *
from scan_engine import run,need,probability
from curves import differences
from planes import points


def audit(m,t,count):
    revealed = {}
    sent = used = 0
    distances = []
    for time,new,mask,old,checks,c,busy,before,probes,after,active,done in t['events']:
        assert old==used and before==(1<<sent)-1 and c==old+len(checks)
        for j,v in new:
            assert 1<=j<=sent and j not in revealed and t['ends'][j-1]==time
            revealed[j] = v
        assert mask==sum(1<<(j-1) for j in revealed) and busy==sent-len(revealed)
        assert all(i in revealed for i in range(1,c+1)) and c+1 not in revealed
        used = c
        added = after.bit_length()-sent
        assert 0<=added<=4-busy and active==busy+added
        if m!='S0' and not done:
            visible = revealed.values() if m=='G' else [revealed[j] for j in range(1,c+1)]
            a,b = (sorted(Counter(visible).values(),reverse=True)+[0,0])[:2]
            k = len(visible)
            d = min(32-k,max(2-k,need(a,b)))
            u = sent-k
            assert added==min(4-busy,32-sent,max(0,d-u))
            distances.append([time,sent,c,k,a,b,u,d,added])
            assert len(probes)==added+int(added<min(4-busy,32-sent))
            for i,p in enumerate(probes):
                assert p[:5]==[sent+i,k,a,b,u+i] and p[6]==probability(a+u+i,b)
                assert p[7]==(i<added)==(u+i<d)
            count['distance_steps'] += 1
            count['probes'] += len(probes)
            count['grants'] += added
        else:
            assert not probes and added==int(not done)
        sent += added
        count['event_steps'] += 1
    assert done and used==sent==len(revealed)==t['n'] and not active
    return distances


def compare(tag,obj,indices,h,count):
    row = dict(zip(('cell','qid','seed','side'),tag))
    row['old'] = obj['old']
    labels = {}
    ids = [labels.setdefault(x,len(labels)) for x in obj['answers']]
    assert ids==obj['votes']
    details = {}
    for m in REAL:
        calls = []
        def take(j):
            assert len(calls)==j
            calls.append(j)
            i = indices[j]
            return ids[i],obj['d'][i]
        r = run(m,take)
        check(h[m]==r,'engine mismatch',tag,m,r if h[m]!=r else None)
        details[m] = audit(m,r,count)
        if m=='S0':
            s = r
            n = s['n']
            row.update(n=n,W=s['W'],S0_T=s['T'])
        assert n==r['n']==r['issued']==r['finished']==len(r['consumed'])==len(calls)
        assert r['W']==s['W']==s['T'] and r['winner']==s['winner'] and not r['cancelled']
        assert 1<=r['peak']<=(4 if m!='S0' else 1) and max(s['cost'])<=r['T']<=s['W']<=4*r['T']
        assert all(r['ends'][i]==r['starts'][i]+obj['d'][indices[i]] for i in range(n))
        count['method_paths'] += 1
        count['slot_records'] += n
        if m!='S0':
            for k in 'T W n issued finished cancelled peak bursts certified'.split():
                row[m+'_'+k] = r[k]
            row[m+'_consumed'] = len(r['consumed'])
            row[m+'_same_stop'] = int(n==r['n'])
            row[m+'_same_winner'] = int(s['winner']==r['winner'])
            for k,x in enumerate(r['tau'],1):
                row[m+str(k)] = x
    p,g = h['P'],h['G']
    dt = [x-y for x,y in zip(p['starts'],g['starts'],strict=True)]
    assert min(dt)>=0 and p['T']>=g['T']
    count['slot_pairs'] += len(dt)
    count['late'] += sum(v<0 for v in dt)
    count['slower'] += int(p['T']<g['T'])
    row.update(early=sum(v>0 for v in dt),advance=sum(dt),late=sum(v<0 for v in dt),
               gain=p['T']-g['T'],gaps=g['holes'],local=g['local'])
    d,z,loss = differences(p['tau'],g['tau'])
    assert loss==min(sum((p['tau'][i]-g['tau'][i])*v[i] for i in range(4)) for v in points(1))
    row.update(D1=d[0],D2=d[1],D3=d[2],delta30=z,reverse=int(row['gain']>0 and z<0),
               risk=int(loss<0),min_delta12=int(loss*12))
    assert loss*12==row['min_delta12']
    x = [obj['answers'][j] for j in indices[:n]]
    y = [j for j in indices[:n] if obj['d'][j]==0]
    for value,k in [('','empty'),('No','No'),('ERR','ERR')]:
        row[k] = x.count(value)
        row[k+'_won'] = int(labels.get(value)==s['winner'])
    row.update(zero=len(y),zero_votes_for_winner=sum(ids[j]==s['winner'] for j in y),
               zero_winner=int(any(ids[j]==s['winner'] for j in y)),verified=int(all(h[m]['n']==n for m in REAL)))
    count['paths'] += 1
    return row,details


if __name__=='__main__':
    guard('schedule')
    files,stats = [],{}
    (P/'repeat').mkdir()
    for cell in read(P/'paired.json')['cells']:
        count = Counter()
        items = read(P/(cell+'.pool'))
        perm = (P/(cell+'.bin')).read_bytes()
        bykey = {obj['qid']:(i,obj) for i,obj in enumerate(items)}
        first = {}
        for b,name in blocks(cell):
            path = P/'repeat'/(name+'.csv')
            proof = P/(name+'.audit.gz')
            rows = []
            with gzip.open(P/(name+'.gz'),'rb') as stream,gzip.open(proof,'xt',compresslevel=1) as out:
                for line in stream:
                    tag,slots,h = json.loads(line)
                    c,q,seed,side = tag
                    try:
                        j,obj = bykey[q]
                        pos = 3840*seed+128*j+(0 if side=='A' else 32)
                        assert c==cell and b==seed//25 and bytes(slots)==perm[pos:pos+32]
                        row,detail = compare(tag,obj,slots,h,count)
                    except Exception:
                        check(False,'scan failure',tag,name)
                    for k in ('late','risk','reverse','early','gain'):
                        if row[k]:
                            first.setdefault(k,tag)
                    rows.append(row)
                    out.write(json.dumps([tag,hashlib.sha256(line).hexdigest(),detail])+'\n')
            assert len(rows)==1500
            write(path,rows)
            files.extend([path,proof])
        assert count['paths']==6000 and count['grants']==count['slot_pairs']*2
        stats[cell] = dict(counts=dict(count),first=first)
    save(P/'verified.json',stats)
    seal('verify',files+[P/'verified.json'])
    print('Exact event agreement',len(stats),now())
