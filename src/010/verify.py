"""Independent engine, event replay, work accounting and rational checkpoints."""
import gzip
from collections import Counter,defaultdict
from fractions import Fraction as F
from store import *
from scan_engine import run,hit


def replay_events(m,trial):
    # A separate observer sees arrivals only, including 0-length microsteps.
    labels = {}
    consumed = 0
    area = 0
    prev = 0
    active = 0
    issued = 0
    local = 0
    for time,arrived,mask,old,checks,c,busy,mask0,proposals,mask1,left,stop in trial['events']:
        assert time>=prev and 0<=active<=4 and old==consumed and mask0==(1<<issued)-1
        area += active*(time-prev)
        prev = time
        for j,x in arrived:
            assert j not in labels and j<=issued
            labels[j] = x
        assert busy==active-len(arrived) and mask==sum(1<<(j-1) for j in labels)
        assert c==consumed+len(checks)
        consumed = c
        assert all(j in labels for j in range(1,c+1)) and (stop or c+1 not in labels)
        candidate = mask1.bit_length()
        if m in ('B','P','G'):
            assert not stop or not proposals
            known = labels if m=='G' else {j:labels[j] for j in range(1,c+1)}
            counts = sorted(Counter(known.values()).values(),reverse=True)+[0,0]
            for note in proposals:
                j,k,a,b,u,lo,hi,ok = note[:8]
                assert (j,k,a,b,u)==(issued,len(known),counts[0],counts[1],issued-len(known))
                assert ok==(j<2 or 20*hi[0]<=19*hi[1])
                if ok:
                    assert not hit(a+u,b) and j<32 and j-len(labels)<4
                    if m=='G':
                        pref = sorted(Counter(labels[t] for t in range(1,c+1)).values(),reverse=True)+[0,0]
                        denied = hit(pref[0]+j-c,pref[1])
                        assert note[8]==int(not denied)
                        local += int(denied)
                    issued += 1
            assert issued==candidate
        issued = candidate
        assert mask1==(1<<issued)-1 and issued-len(labels)==left
        active = left
    assert stop and area==trial['W'] and issued==trial['issued'] and local==trial['local']
    assert trial['consumed'][-1]==trial['T']==max(trial['ends'][:consumed])
    if m!='Q':
        assert not active and issued==consumed


def independent_row(tag,item,seq,proof,row,gold):
    assert key(row)=={k:str(v) for k,v in tag.items()}
    values = {k:int(v) for k,v in row.items() if k not in ('qid','side')}
    scalar = {}
    last = None
    for m in MODES:
        called = []
        def take(i):
            assert i==len(called)
            called.append(i)
            idx = seq[i]
            return item['answers'][idx],item['fees'][idx]
        a = run(m,take)
        check(a==proof[m],'second engine',tag,m,a if a!=proof[m] else None)
        replay_events(m,a)
        if m=='S0':
            truth = a
        n = truth['n']
        assert a['n']==n and a['winner']==truth['winner']
        assert a['W']>=truth['W'] and (m=='Q' or a['W']==truth['W'])
        assert 0<=a['W']<=4*a['T'] and max(a['cost'][:n])<=a['T']
        assert len(called)==a['issued']==a['finished']+a['cancelled']
        scalar.update({m+'_'+k:a[k] for k in 'T W n issued finished cancelled peak bursts certified'.split()})
        scalar.update({m+'_'+k:v for k,v in dict(events=len(a['events'])-1,idle=a['T']*4-a['W'],
                       same_winner=1,same_stop=1,same_work=int(a['W']==truth['W']),
                       correct=int(a['winner']==str(gold))).items()})
        if last:
            ds = [last['starts'][j]-a['starts'][j] for j in range(n)]
            assert min(ds)>=0 and a['T']<=last['T']
            field = prev+m+'_'
            scalar.update({field+'early':n-ds.count(0),field+'advance':sum(ds),
                           field+'late':0,field+'gain':last['T']-a['T']})
        if m=='G':
            scalar.update(holes=a['holes'],local=a['local'])
        if m=='Q':
            cost = sum(a['T']-a['starts'][k-1] for k in a['cut'])
            scalar.update(extra=a['issued']-n,wasted=a['finished']-n,waste_work=a['W']-truth['W']-cost,
                          cancel_work=cost,extra_work=a['W']-truth['W'],same_time_Q=int(last['T']==a['T']),
                          zero_cost_slots=truth['cost'].count(0),history_error=0,unsafe_issues=0)
        last,prev = a,m
    assert set(row)==set(scalar)|set(tag) and all(values[k]==v for k,v in scalar.items())
    return scalar


def summarize(rows):
    ref = {}
    for m in MODES:
        ts = sorted(x[m+'_T'] for x in rows)
        ref[m] = {k:sum(x[m+'_'+k] for x in rows) for k in
                  'T W issued finished n cancelled events peak bursts idle correct'.split()}
        ref[m]['quantiles'] = [ts[(len(ts)*p-1)//100] for p in (50,90,95,99)]
    ref['groups'] = {}
    for x in rows:
        n = x['S0_n']
        tier = '4' if n<5 else '5-8' if n<=8 else '9-16' if n<=16 else '17-31' if n<32 else '32'
        for group in ('all','fold'+str(x['fold']),'side'+x['side'],'block'+str(x['seed']//25),
                      'n'+tier,x['qid']):
            acc = ref['groups'].setdefault(group,[0]*14)
            for j,k in enumerate([1,x['P_T']-x['G_T'],int(x['P_T']>x['G_T']),int(x['P_T']==x['G_T'])]+
                                 [x[m+'_'+a] for m in MODES for a in 'TW']):
                acc[j] += k
    groups = ref['groups']
    allrows = groups['all']
    def rate(num,den):
        return F(100*num,den) if den else 'NA'
    def omit(ids):
        return rate(allrows[1]-sum(groups[q][1] for q in ids),allrows[8]-sum(groups[q][8] for q in ids))
    ids = sorted({r['qid'] for r in rows},key=lambda q:(-groups[q][1],q))
    ref['loo'] = {q:omit([q]) for q in ids}
    ref['top'] = ids[:5]
    ref['rest'] = omit(ids[:5])
    ref['R'] = omit([])
    positive = sum(groups[q][1]>0 for q in ids)
    ref['criteria'] = dict(main=allrows[8]>0 and allrows[1]*20>=allrows[8],
           folds=all(groups['fold'+str(j)][1]>0 for j in range(5)),
           sides=all(groups['side'+k][1]>0 for k in 'AB'),questions=positive>=40,
           deletion=all(v!='NA' and v>=4 for v in ref['loo'].values()))
    return ref


if __name__=='__main__':
    assert __debug__
    guard('tests','input','schedule','scored')
    data = read(OLD/'features.json')
    buf = (OLD/'permutations.bin').read_bytes()
    labels = read(OLD/'gold.json')
    rows = []
    digests = {}
    for f,b,name in chunks():
        header = records(P/'repeat'/(name+'.csv'))
        observed = hashlib.sha256()
        with gzip.open(P/(name+'.gz'),'rb') as stream:
            for raw,row in zip(stream,header,strict=True):
                tag,proof = json.loads(raw)
                j,item = next((j,x) for j,x in enumerate(data) if x['qid']==tag['qid'])
                assert item['fold']==tag['fold']==f and tag['seed']//25==b
                off = 25600*tag['seed']+128*j+(0 if tag['side']=='A' else 32)
                seq = buf[off:off+32]
                try:
                    result = independent_row(tag,item,seq,proof,row,labels[tag['qid']])
                except Exception:
                    check(False,'audit row',name,tag)
                rows.append({**tag,**result})
                observed.update(raw)
        digests[name] = observed.hexdigest()
        if b==3:
            print('Engine L checked',f,now(),flush=True)
    assert len(rows)==40000
    save(P/'verified.json',dict(ref=summarize(rows),matched_log_streams=digests,time=now()))
    seal('verify',[P/'verified.json',P/'scored.lock.json'])
