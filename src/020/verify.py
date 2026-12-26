"""Independent raw-shard verifier. Alternate grouping, scalar quantization,
merge-scan midranks, reversed traversal and direct recomputation of decisions."""
from source import *
from collections import defaultdict,Counter
from array import array
from fractions import Fraction as F
from itertools import groupby
import math


def scan(ref,queries):
    merged = [(x,None) for x in ref]+[(x,i) for i,x in queries.items()]
    merged.sort(key=lambda v:v[0])
    before = 0
    for x,group in groupby(merged,key=lambda v:v[0]):
        ids = [i for _,i in group]
        n = ids.count(None)
        value = F(2*before+n,2*len(ref))
        for i in ids:
            if i is not None:
                yield i,value
        before += n
    assert before==len(ref)


def independent():
    guard('reward')
    keys = load('keys.bin')
    ids,index,shared,ref = load('groups.bin')
    meta,pairs = load('eligible.bin')
    actions = load('actions.bin')
    pools,points = load('ranks.bin')
    labels = load('labels.bin')
    data,_ = load('ledger.bin')
    link = load('qid.bin')
    locations,answers,values = defaultdict(list),{},{}
    den = Counter()
    for step in STEPS:
        seen = set()
        k = 0
        for cols in batches('verify',step,64):
            steps,uids,prompts,seq,lp,score,acc = cols
            for start in range(0,len(seq),16):
                loc = step,k
                tokens = prompts.slice(start,16).to_pylist()
                assert all(z==tokens[0] for z in tokens) and steps.slice(start,16).to_pylist()==[step]*16
                uid, = set(uids.slice(start,16).to_pylist())
                assert uid not in seen and uid.strip()
                seen.add(uid)
                key = array('i',tokens[0]).tobytes()
                q = keys[key]
                assert index[loc]==q
                locations[q].append(loc)
                # Compare raw tokens directly for duplicates. Keep only intersection groups for edge checks.
                canonical = {}
                slots,loops,sizes = [],{},{}
                for i in range(16):
                    j = start+i
                    row = seq[j].as_py()
                    size = len(row)
                    sizes[i] = size
                    assert size==meta[loc][2][i] and 0<=min(row)<=max(row)<=151935
                    y = score[j].as_py()
                    assert y==acc[j].as_py()==labels[loc][i]
                    body = row[:-1] if row[-1]==151643 else row
                    loops[i] = len(body)>=128 and body[-32:]*4==body[-128:]
                    assert loops[i]==meta[loc][3][i]
                    if row[-1]!=151643 or len(row)<2 or row.count(151643)!=1:
                        continue
                    b = array('i',row).tobytes()
                    if b in canonical:
                        continue
                    canonical[b] = i
                    slots.append(i)
                    logs = lp[j].values.to_numpy().tolist()
                    assert len(logs)==size
                    x = F(sum(round(a*1000000) for a in logs),size)
                    assert points[loc,i][0]==x
                    values[loc,i] = x
                assert slots==meta[loc][0]
                if q in link:
                    answers[loc] = {i:b for b,i in canonical.items()},loops,sizes
                k += 1
        assert k==256
        budget()
        if step%16==0:
            print('verified source',step,now(),flush=True)
    test = {q for q,v in locations.items() if len(v)==2}
    assert test==set(shared) and set(locations)-test==set(ref)
    windows = {s:('E1' if s<33 else 'E2' if s<=64 else 'L1' if s<969 else 'L2') for s in STEPS}
    ranks,center = {},{}
    for h in ['E1','E2','L1','L2']:
        subset = {key:x for key,x in values.items() if windows[key[0][0]]==h}
        reference = sorted(x for (loc,i),x in subset.items() if index[loc] not in test)
        assert reference==pools[h]
        n = len(reference)
        med = (reference[(n-1)//2]+reference[n//2])/2
        for key,v in scan(reference,subset):
            x = subset[key]
            ranks[key] = v
            center[key] = x-med
            assert points[key][1:3]==(v,x-med)
    assert len(ranks)==len(points)
    print('ranks verified',len(ranks),now(),flush=True)
    for q in test:
        e,l = locations[q]
        assert ids[0][q]==e and ids[1][q]==l
        out,within = data[link[q]]
        counts = Counter()
        for h,(a,b) in enumerate(((e,l),(e,e),(l,l))):
            expected = {(i,j):(flag,narrow,act) for (i,j,flag,narrow),act in zip(pairs[q][h],actions[q][h],strict=True)}
            assert len(expected)==len(actions[q][h])
            A,U,X = answers[a]
            B,V,Y = answers[b]
            for j in reversed(B):
                for i in reversed(A):
                    if (h and i>=j) or A[i]==B[j] or 10*abs(X[i]-Y[j])>min(X[i],Y[j]):
                        continue
                    pos,z = (a,i),(b,j)
                    testvals = [(values[pos],values[z]),(ranks[pos],ranks[z]),(-X[i],-Y[j])]
                    if not h:
                        testvals = [(0,1),(1,0),(0,0),*testvals[:2],(center[pos],center[z]),testvals[2],(X[i],Y[j])]
                    acts = tuple(0 if x>y else 2 if x<y else 1 for x,y in testvals)
                    clean = not (U[i] or V[j])
                    tight = 20*abs(X[i]-Y[j])<=min(X[i],Y[j])
                    assert expected.pop((i,j))==(clean,tight,bytes(acts))
                    left,right = labels[a][i],labels[b][j]
                    if h:
                        den['within'] += 1
                        counts[h,'all_pairs'] += 1
                        counts[h,'discord'] += int(left!=right)
                        for rule,r in zip('RCS',acts):
                            counts[h,rule+'allT'] += int(r==1)
                            counts[h,rule+'T'] += int(left!=right and r==1)
                            counts[h,rule+'W'] += int(left!=right and r==2*right)
                    else:
                        den['cross'] += 1
                        for mode,keep in [('main',1),('noloop',clean),('tight',tight)]:
                            if keep:
                                t = mode,str(left)+str(right)
                                counts[t,'n'] += 1
                                for rule,p in zip('LEURCMSG',acts):
                                    counts[t,rule+'2'] += int(p==2)
                                    counts[t,rule+'T'] += int(p==1)
                                gain = [p*right+(2-p)*left for p in acts]
                                counts[t,'better'] += max(0,gain[4]-gain[3])
                                counts[t,'worse'] += max(0,gain[3]-gain[4])
            assert not expected
        for mode,rows in out.items():
            for cat,row in rows.items():
                assert all(counts[(mode,cat),k]==v for k,v in row.items() if isinstance(v,int))
        for j,r in enumerate(within,1):
            assert all(counts[j,k]==v for k,v in r.items() if isinstance(v,int))
    save(P/'verified.json',dict(all_groups=len(index),all_kept=len(values),reference=sum(map(len,pools.values())),
        intersection=len(test),cross=den['cross'],within=den['within'],exact=True))
    lock('verified',['verified.json','verify.access'],'reward')


if __name__=='__main__':
    independent()
