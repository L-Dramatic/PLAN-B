"""Independent replay and trace audit after the no-label schedule lock."""
from collections import Counter
import gzip
from store import *
from alternate import run
from audit import check_path,pilot


def audit(name,a,s,g,meta,total):
    check_path(name,a,g,s,meta)
    kind = name.split('_')[-1]
    limited = kind in ('F','R')
    n,w = s['n'],s['work']
    X = a['work']-w
    z = 4*a['V']+a['work']
    assert z==sum((i+4)*t for i,t in enumerate(a['tau'],1))
    issued = len(a['starts'])
    cancelled = a['ends'].count(None)
    unused = issued-cancelled-n
    paid = sum(x for j,x in enumerate(a['cost']) if a['ends'][j] is None)
    waste = sum(x for j,x in enumerate(a['cost']) if j>=n and a['ends'][j] is not None)
    assert paid+waste==X
    violation = 0
    pauses = resumes = oldB = 0
    prevh = 0
    for j,e in enumerate(a['events']):
        t,arrivals,mask,h,c,E,S,U,B,L,live,off,on,progress,visible,transfer,end,proof = e
        assert visible==mask&((1<<h)-1) and visible&((1<<c)-1)==(1<<c)-1
        assert E==sum(progress[:h]) and U==sum(progress[h:]) and U<=S
        assert 0<=prevh<=h and (live or end) and (not end or not live)
        if kind!='Q':
            assert h<=n and len(progress)<=h+1
        if limited:
            debt = S if kind=='F' else U
            violation = max(violation,debt-B,U-E//20)
            if not end:
                assert L==B-debt
                if a['trigger'] and j>=a['trigger'][1]:
                    assert B==(E//20 if arrivals else oldB)
                else:
                    assert not (S or U or B)
            oldB = B
        if not end and kind=='Q1' and h+1 in live:
            assert all(i in live or mask>>(i-1)&1 for i in range(1,h+1))
        prevh = h
        pauses += len(off)
        resumes += len(on)
    total['events'] += len(a['events'])
    total['slots'] += issued
    total['methods'] += 1
    total['triggered'] += bool(a['trigger'])
    total['necessary'] += n
    assert not violation
    out = dict(n=a['n'],W=a['work'],X=X,V=a['V'],Z=z,issued=issued,finished=issued-cancelled,
               cancelled=cancelled,cancel_work=paid,unused=unused,waste=waste,
               complete=int(s['cost']==a['cost'][:n]),same=int(s['winner']==a['winner']),
               peak=max(len(e[10]) for e in a['events']),pauses=pauses,resumes=resumes,
               transfers=sum(e[15]>0 for e in a['events']),promoted=sum(a['pre'][:n]),S=sum(a['pre']),
               violation=violation,over=int(20*X>w),switched=int(bool(a['trigger'])))
    for k,t in enumerate(a['tau'],1):
        out['tau'+str(k)] = t
    return {name+'_'+k:v for k,v in out.items()}


if __name__=='__main__':
    guard('schedule')
    files,summary = [],{}
    (P/'repeat').mkdir()
    for cell in CELLS:
        data = {r['qid']:(j,r) for j,r in enumerate(read(OLD/(cell+'.pool')))}
        perm = (OLD/(cell+'.bin')).read_bytes()
        total = Counter()
        for b,name in blocks(cell):
            prior = records(LAST/'repeat'/(name+'.csv'))
            path = P/'repeat'/(name+'.csv')
            proof = P/(name+'.interval.gz')
            rows = []
            with gzip.open(PREV/(name+'.gz'),'rb') as prev,gzip.open(P/(name+'.gz'),'rb') as stream, gzip.open(proof,'xt',compresslevel=1) as log:
                for raw,ref,row in zip(stream,prev,prior,strict=True):
                    key,idx,first = json.loads(raw)
                    tag,order,base = json.loads(ref)
                    c,q,seed,side = key
                    try:
                        assert tag==key and idx==order and c==cell and b==seed//25
                        old = dict(zip(('cell','qid','seed','side'),tag))
                        assert all(str(v)==row[k] for k,v in old.items())
                        j,obj = data[q]
                        offset = (30*seed+j)*128+32*(side=='B')
                        assert bytes(idx)==perm[offset:offset+32]
                        labels = list(dict.fromkeys(obj['answers']))
                        def draw(i):
                            slot = idx[i]
                            return labels.index(obj['answers'][slot]),obj['d'][slot]
                        s,g = base['S0'],base['G']
                        meta = pilot(g)
                        # Alternative pilot from launch and return receipts. All real lengths are positive.
                        seq = sorted(range(g['n']),key=lambda i:(g['ends'][i],i))
                        assert [i+1 for i in seq[:4]]==meta['first']
                        assert len({draw(i)[0] for i in seq[:4]})==meta['d']
                        new = dict(**old,d=meta['d'],n=s['n'],W=s['work'])
                        segments = {}
                        for m in NEW:
                            a,units = run(m,draw)
                            check(a==first[m],'independent event mismatch',key,m,a if a!=first[m] else None)
                            total['intervals'] += len(units)
                            segments[m] = units
                            new.update(audit(m,a,s,g,meta,total))
                        rows.append(new)
                        total['paths'] += 1
                        log.write(json.dumps([tag,hashlib.sha256(raw).hexdigest(),meta,segments],separators=(',',':'))+'\n')
                    except Exception:
                        check(False,'first audit issue',tag,name)
            assert len(rows)==1500
            write(path,rows)
            files.extend([path,proof])
        assert total['methods']==48000 and total['paths']==6000
        print('Independent events matched',cell,now(),flush=True)
        summary[cell] = total
    save(P/'verified.json',summary)
    seal('verify',files+[P/'verified.json'])
