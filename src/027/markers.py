"""Two balanced-brace implementations and two token slicing paths."""
import array
import re
from itertools import groupby
from base import *

SPACE=' \t\v\r\n\f'
OPEN=re.compile(r'\\boxed[ \t\v\r\n\f]*\{')

def escaped(text,i):
    j=i
    while j and text[j-1]=='\\':
        j-=1
    return (i-j)%2

def scan(text):
    out=[]
    for m in OPEN.finditer(text):
        if escaped(text,m.start()):
            continue
        depth=1
        for i in range(m.end(),len(text)):
            if text[i] in '{}' and not escaped(text,i):
                depth+=1 if text[i]=='{' else -1
                if not depth:
                    if text[m.end():i].strip():
                        out.append((m.start(),i+1))
                    break
    return out

def stack(text):
    # Match all unescaped braces globally, then look backwards for the command.
    left=[]
    spans=[]
    for m in re.finditer(r'(?:\\\\)+|\\[{}]|[{}]',text):
        if m[0]=='{':
            left.append(m.start())
        elif left and m[0]=='}':
            j=left.pop()
            k=j
            while k>0 and text[k-1] in SPACE:
                k-=1
            if k<6 or text[k-6:k]!='\\boxed' or not text[j+1:m.start()].strip():
                continue
            if (k-6-len(text[:k-6].rstrip('\\')))%2==0:
                spans.append((k-6,m.end()))
    return sorted(spans)

def repeat(ids):
    if len(ids)<256:
        return None,False
    a=ids[-256:]
    u=len({tuple(a[i:i+8]) for i in range(249)})
    return u,u*2<=249

def native(x):
    assert type(x) in (int,float) and 0<=x<=3072 and int(x)==x
    return int(x),x==3072

def attach(s):
    return s if s.endswith(EOS) else s+EOS

def visible(t,ids):
    return t.decode(ids[:-1] if ids[-1:]==[EID] else ids,skip_special_tokens=False)

def slice_start(p,j,L):
    return j[len(p):][:max(0,L-len(p))]

def init():
    global tok,special
    tok=tokenizer()
    special={i for i,v in tok.get_added_tokens_decoder().items() if v.special}
    budget()

def signature(ids):
    return sha(array.array('I',ids).tobytes())

def parse(x):
    k=x.get('question_key') or x['input']
    assert isinstance(k,str) and k and isinstance(x['input'],str) and x['input']
    assert type(x['output'])==str and type(x['score']) in (int,float) and x['score'] in (0,1)
    s=next(x[f] for f in ['behavior_logp_mean','rollout_logp_mean','logp_mean'] if x.get(f)!=None)
    assert type(s) in (int,float) and math.isfinite(s)
    return k,int(x['score']),s

def one(x,raw,step,i,meta,ep,ec,ej):
    q,label,score,rank=meta
    a,s=x['input'],x['output']
    p,c,j=ep.ids,ec.ids,ej.ids
    r=j[len(p):]
    assert 0<len(p)<2048
    b=visible(tok,r)
    ospan,bspan=scan(s),scan(b)
    u,rep=repeat(c)
    length,cap=native(x['response_length'])
    # Second JSON read, field resolution, individual encoding, independent stack parser.
    z=json.loads(raw.decode('utf8'))
    v=z.get('behavior_logp_mean')
    if v is None:
        v=z.get('rollout_logp_mean')
    if v is None:
        v=z['logp_mean']
    assert (int(z['step']),z['score'],v)==(step,label,score)
    text=z['output']
    joined=z['input']+text+EOS*int(text[-len(EOS):]!=EOS)
    pref=tok.encode(z['input']).ids
    ans=tok.encode(text,add_special_tokens=False).ids
    whole=tok.encode(joined)
    assert pref==p and ans==c and whole.ids==j
    tail=whole.ids[len(pref):]
    assembly=pref+tail
    def readback(seq):
        end=len(seq)-int(bool(seq) and seq[-1]==151643)
        return tok.decode(seq[:end],False)
    full=readback(tail)
    assert full==b and stack(full)==bspan and stack(text)==ospan
    assert length==z['response_length'] and cap==(length==3072)
    if len(ans)>=256:
        distinct=len(set(zip(*(ans[-256+k:] for k in range(8)))))
        assert distinct==u and (1-distinct/249>=.5)==rep
    else:
        assert u is None and not rep
    pa=z.get('parsed_answer')
    last=s[s.index('{',ospan[-1][0])+1:ospan[-1][1]-1].strip() if ospan else None
    row=dict(q=q,label=label,score=score,rank=rank,step=step,line=i,uid=x['uid'],p=len(p),c=len(c),
             j=len(j),r=len(r),native=length,cap=int(cap),repeat=int(rep),distinct=u,
             clean=int(not (cap or rep)),existing=int(s.endswith(EOS)),end=int(r[-1:]==[EID]),
             mismatch=int(p!=j[:len(p)]),changed=int(s!=b),O=int(bool(ospan)),B=int(bool(bspan)),
             raw_spans=ospan,full_spans=bspan,parsed_present=int('parsed_answer' in z),
             parsed=int(pa is not None and str(pa).strip()!=''),
             match=int(last is not None and pa is not None and str(pa).strip()==last),
             joint_start=ej.offsets[len(p)] if r else None)
    if rank==1 and len(c)>=4095:
        freq=collections.Counter(tuple(c[k:k+8]) for k in range(len(c)-7))
        row['long_check']=dict(native_delta=len(c)-length,special=sum(t in special for t in c),
                               roundtrip=tok.decode(c,False)==s,batch_equals_single=True,
                               most_common_count=freq.most_common(1)[0][1],
                               longest_run=max(len(list(g)) for _,g in groupby(c)),
                               repeated_grams=len(c)-7-len(freq),distinct_tail=u,
                               evidence='student segmentation expands relative to stored teacher length; teacher IDs unavailable')
    for L,name in [(2048,'main'),(1024,'small')]:
        ids=slice_start(p,j,L)
        view=visible(tok,ids)
        spans=scan(view)
        check=assembly[:L][len(pref):]
        verify=stack(readback(check))
        assert ids==check and spans==verify
        assert all(pair in bspan for pair in spans)
        y=int(bool(bspan) and not spans)
        assert y==int(len(stack(full))>0 and not verify)
        lost=int(bool(bspan) and bspan[-1] not in spans)
        # Verify the decoded character cut even at an incomplete UTF-8 code point.
        n=len(ids)-int(ids[-1:]==[EID])
        partial=not b.startswith(view)
        common=len(view)
        if partial:
            while common and view[common-1]=='\ufffd' and not b.startswith(view[:common]):
                common-=1
            assert b.startswith(view[:common])
        assert spans==[m for m in bspan if m[1]<=common]
        end=len(p)+n
        off=ej.offsets[end-1] if n else None
        offset_box=None
        if lost or partial or (len(ids)<len(r) and bspan):
            assert whole.offsets[end-1]==off if n else off is None
            # Independent reassembly of the prefix at the last token offset.
            assert readback(whole.ids[:len(pref)+len(check)][len(pref):])==view
            if n and not row['mismatch'] and b==s.removesuffix(EOS):
                cut=off[1]-len(a)
                offset_box=scan(s[:cut])
                assert offset_box==spans
        row[name]=dict(V=int(bool(spans)),Y=y,last=lost,spans=spans,tokens=len(ids),
                       eos_only=int(len(r)==len(ids)+1 and r[-1:]==[EID]),
                       partial=int(partial),offset=off,chars=common,offset_checked=offset_box is not None,
                       signature=signature(ids))
    return row

def work(job):
    step,file,idx=job
    raw=lines(step,file)
    selected=sorted(idx)
    out=P/f'part-{step}.jsonl'
    with out.open('x',encoding='utf8') as f:
        for start in range(0,len(selected),32):
            subset=selected[start:start+32]
            xs=[json.loads(raw[i-1]) for i in subset]
            prompts=tok.encode_batch([x['input'] for x in xs])
            orig=tok.encode_batch([x['output'] for x in xs],add_special_tokens=False)
            joint=tok.encode_batch([x['input']+attach(x['output']) for x in xs])
            for i,x,a,b,c in zip(subset,xs,prompts,orig,joint,strict=True):
                row=one(x,raw[i-1],step,i,idx[i],a,b,c)
                print(json.dumps(row,separators=(',',':')),file=f)
    budget()
    return dict(step=step,pid=os.getpid(),peak=peak(),rows=len(idx),sha256=sha(out.read_bytes()),cpu=time.process_time())
