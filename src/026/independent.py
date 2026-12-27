"""Second pass: independent parsing, random index stream, explicit slices and direct pair counting."""
import itertools,random
from base import *
from collections import Counter,defaultdict

def explicit(p,c,limit):
    # Byte values stand for prompt, response and EOS. No tokenizer IDs persist.
    seq=b'q'*p+b'a'*c+b'e'
    tail=seq[-limit:]
    head=seq[:limit]
    k=tail.count(b'q')
    return ('Z' if not k else 'F' if k==p else 'P',c-head.count(b'a'),int(b'e' not in head and c==head.count(b'a')))

def random_index(gen,n):
    while True:
        x=gen.getrandbits(n.bit_length())
        if x<n:
            return x

def randomize(gen,seq):
    for k in range(len(seq),1,-1):
        x=random_index(gen,k)
        seq[x],seq[k-1]=seq[k-1],seq[x]

def select(pools,prompts):
    t,r,ratios={},{},{}
    gen=random.Random(42)
    for q,pair in pools.items():
        if not all(pair):
            continue
        t[q]=[max(rows,key=lambda key:(rows[key],-key[0],-key[1])) for rows in pair]
        r[q]=[list(rows)[random_index(gen,len(rows))] for rows in pair]
        ratios[q]=len(pair[0])/(len(pair[0])+len(pair[1]))
    order=list(r)
    randomize(gen,order)
    fixed=sorted(sorted(t,key=prompts.get),key=ratios.get,reverse=True)
    randomize(random.Random(43),fixed)
    return t,r,dict(T=fixed,R42=order)

def enumerate_pair(pair,states):
    tally=Counter(states[x]+states[y] for x in pair[0] for y in pair[1])
    assert sum(tally.values())>0
    return {k:tally[k] for k in CELLS}|dict(event=tally['FZ']+tally['ZF'],den=sum(tally.values()))

def enumerate_loss(pair,loss):
    types=Counter()
    for i,j in itertools.product(*pair):
        x,e=loss[i]
        y,f=loss[j]
        types['den']+=1
        types['either']+=bool(x)!=bool(y)
        types['pos_only']+=bool(x) and not y
        types['neg_only']+=bool(y) and not x
        types['both']+=bool(x and y)
        types['neither']+=not(x or y)
        types['pos_eos']+=e
        types['neg_eos']+=f
        types['pos_loss']+=bool(x)
        types['neg_loss']+=bool(y)
    return dict(types)

def check_raw(prompt_main,lens,first,orders,records,summary):
    tok=tokenizer()
    wanted=set(list(first['T'])[:256])|{r['key'] for r in records[:256]}
    pools,prompts,inverse,seen={},{},{},{}
    duplicates=Counter()
    track=set()
    n=checks=boundaries=prompt_checks=0
    auditgrid=defaultdict(dict)
    lost={}
    labels=Counter()
    for s,lines in chunks('independent'):
        for idx,line in enumerate(lines):
            raw=json.loads(line.decode('utf8'))
            text=raw['input']
            key=raw.get('question_key')
            if not key:
                key=text
            assert isinstance(key,str) and isinstance(text,str) and key and text
            if key not in prompts:
                assert text not in inverse
                prompts[key]=text
                inverse[text]=key
            assert prompts[key]==text and inverse[text]==key
            q=inverse[text]
            val=raw['score']
            assert type(val) in (int,float) and val in [0,1]
            side=0 if val==1 else 1
            labels[side]+=1
            assert int(raw['step'])==s and seen.setdefault((s,raw['uid']),q)==q
            ident=(s,idx+1)
            scores=[raw.get(f) for f in ['behavior_logp_mean','rollout_logp_mean','logp_mean']]
            logp=next(z for z in scores if z is not None)
            assert type(logp) in (float,int) and math.isfinite(logp)
            pools.setdefault(q,({},{}))[side][ident]=logp
            ref=(q,side,hashlib.sha256(raw['output'].encode()).digest())
            duplicates[side]+=int(ref in track)
            track.add(ref)
            n+=1
            if q not in first['T']:
                continue
            if q not in prompt_main:
                raise AssertionError('prompt absent')
            original=prompt_main[q]
            if len(pools[q][0])+len(pools[q][1])==1:
                assert len(tok.encode(text,add_special_tokens=False).ids)==original
                prompt_checks+=1
            p=min(original,768)
            c=lens[ident]
            boundary=original in (768,769) or any(abs(c+1-L)<=1 or abs(p+c+1-L)<=1 for L in (2048,4096))
            if q in wanted or boundary:
                assert len(tok.encode(raw['output'],add_special_tokens=False).ids)==c
                checks+=1
                boundaries+=int(boundary)
            for L in (2048,4096):
                state,loss,e=explicit(p,c,L)
                assert state==cut(p,c,L)
                auditgrid[L][ident]=state
                if L==2048:
                    assert (loss,e)==start_loss(p,c)
                    lost[ident]=(loss,e)
    assert (n,len(seen),len(pools),labels[0],labels[1])==(239592,14976,11916,139923,99669)
    assert sum(bool(a) for a,b in pools.values())==10897
    t,r,order=select(pools,prompts)
    assert order==orders and len(t)==N==prompt_checks
    assert len(lens)==len(lost)
    value=defaultdict(list)
    for z,q in zip(records,sorted(t,key=lambda w:w.encode('utf8')),strict=True):
        assert z['key']==q
        sides=pools[q]
        assert list(map(len,sides))==z['pools']
        for arm,chosen in [('T',t[q]),('R42',r[q])]:
            assert [row[:2] for row in first[arm][q]]==chosen
        pos,neg=[sorted(rows,key=lambda i:(-rows[i],i)) for rows in sides]
        a,b=t[q]
        f=[next((i for i in arr if auditgrid[2048][i]=='F'),None) for arr in (pos,neg)]
        assert all(f)==z['eligible']
        fix=f if all(f) else [a,b]
        for j,arr in enumerate((pos,neg)):
            assert z['repair'][j]==dict(rank_drop=arr.index(fix[j]),score_change=sides[j][fix[j]]-sides[j][t[q][j]],
                                        length_change=lens[fix[j]]-lens[t[q][j]])
            assert z['ties'][j]==sum(score==sides[j][t[q][j]] for score in sides[j].values())
        groups=dict(T=[[a],[b]],U=[pos,neg],TU=[[a],neg],UT=[pos,[b]],R42=[[i] for i in r[q]],
                    S=[[i for i in arr if i[0]==arr[0][0]] for arr in (pos,neg)],fix=[[i] for i in fix])
        for k,pair in groups.items():
            assert z['choices'][k]==pair
            assert enumerate_loss(pair,lost)==z['keep_start'][k]
            for L in ([2048,4096] if k in ('U','T') else [2048]):
                name=k if L==2048 else k+'4096'
                grid=enumerate_pair(pair,auditgrid[L])
                assert grid==z['grid'][name]
                value[name].append(grid['event']/grid['den'])
        assert value['fix'][-1]<=value['T'][-1]
    rates={a:100*math.fsum(v)/N for a,v in value.items()}
    for row in summary:
        assert abs(rates[row['arm']]-row['H'])<=1e-8
    assert math.isclose((rates['TU']-rates['U']+rates['T']-rates['UT'])/2+
                        (rates['UT']-rates['U']+rates['T']-rates['TU'])/2,rates['T']-rates['U'],abs_tol=1e-10)
    stats=dict(prompts=prompt_checks,single_checked_questions=len(wanted),single_checked_answers=checks,
               boundary_answers=boundaries,all_candidates=len(lens),duplicate_pos=duplicates[0],duplicate_neg=duplicates[1])
    return np.subtract(value['T'],value['U']),rates,stats

def verify_boot(values,result,hashes):
    n=len(values)
    rnd=np.random.Generator(np.random.PCG64(26026))
    diffs=[]
    for i in range(0,10000,40):
        block=rnd.integers(0,n,(40,n),dtype=np.int64)
        for j,r in enumerate(block):
            assert hashlib.sha256(r.astype('<i8',copy=False).tobytes()).hexdigest()==hashes[i+j]
            diffs.append(float(np.dot(np.bincount(r,minlength=n),values)*100/n))
    err=max(abs(a-b) for a,b in zip(result,diffs,strict=True))
    assert err<=1e-8
    q=np.partition(diffs,[249,9749])
    return float(q[249]),float(q[9749]),err

def decide(h,lower):
    ok=[h['T']>=10 and h['T']-h['U']>=5, lower>0 and h['T']>h['S'],
        h['T4096']*2<=h['T'], h['fix']*20>h['T']]
    return next((i for i,v in enumerate(ok,2) if not v),6)
