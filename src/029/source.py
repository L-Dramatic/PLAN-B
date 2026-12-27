"""029 only. Pure decimal, chat and export ID parsing adapted from PLAN-B 028 align.py."""
import re,json,hashlib
from decimal import Decimal as D
from fractions import Fraction as F
from collections import Counter
from pathlib import Path

EXPECTED={
    'Factuality':(475,402,F(759,2),336,411),
    'Focus':(495,487,477,454,487),
    'Math':(183,142,141,120,149),
    'Precise IF':(160,106,80,50,93),
    'Safety':(450,435,423,384,438)}
FILES={
    'L':(16353802,'c93e6d7d064c47d2236f474d2f7733dac2716485d64c19f193b2d2b0fdd5e14a','Skywork-Reward-V2-Llama-3.1-8B'),
    'Q':(15983955,'0f8921f28f04e4449ec85f1e528dd9b326b211f8a87e3894833d8ba24d6ec574','Skywork-Reward-V2-Qwen3-8B'),
    'W':(16415020,'38e513df9eacd89074653cba25e792ab2dcd38dd5251ee2f0ce80873f2d3dd48','WorldPM-72B')}
FIELDS=('id','text','scores','num_correct','results')

def raw(k):
    n,h,_=FILES[k]
    f=Path('.private/028',k+'.json')
    assert f.resolve()==Path.cwd()/f and f.stat().st_size==n
    b=f.read_bytes()
    assert len(b)==n and hashlib.sha256(b).hexdigest()==h
    return b

def unique(items):
    o=dict(items)
    assert len(o)==len(items),'duplicate key'
    return o

def invalid(v):
    raise ValueError('nonfinite')

def read(b):
    return json.loads(b,parse_float=D,object_pairs_hook=unique,parse_constant=invalid)


# Only scan byte delimiters for excluded array entries. Do not materialize Ties values.
TOK=re.compile(rb'"(?:[^"\\]++|\\.)*"|[][{},:]')
def pieces(b):
    b=b.strip()
    assert b[:1] in (b'[',b'{') and b[-1:]==(b']' if b[0]==91 else b'}')
    depth=0
    pos=1
    for m in TOK.finditer(b,1,len(b)-1):
        c=m[0][0]
        if c in (91,123):
            depth+=1
        elif c in (93,125):
            depth-=1
        elif c==44 and not depth:
            yield b[pos:m.start()]
            pos=m.end()
        assert depth>=0
    assert depth==0
    yield b[pos:-1]

def columns(b):
    fields={}
    for item in pieces(b):
        m=re.match(rb'\s*("(?:[^"\\]|\\.)*")\s*:',item)
        assert m
        key=read(m[1])
        assert key not in fields
        fields[key]=item[m.end():].strip()
    parts=read(fields['subset'])
    assert isinstance(parts,list)
    keep={i:{'subset':s} for i,s in enumerate(parts) if s!='Ties'}
    for k in FIELDS:
        assert fields[k].startswith(b'[')
        count=0
        for i,cell in enumerate(pieces(fields[k])):
            count+=1
            if i in keep:
                keep[i][k]=read(cell)
        assert count==len(parts)
    return parts,keep,read(fields['model'])

def clean(s):
    assert isinstance(s,str)
    return s.replace('\r\n','\n').replace('\r','\n').strip()

def split(text,column=None):
    if isinstance(text,list):
        parts=[(m['role'],clean(m['content'])) for m in text]
        typ='messages'
    else:
        s=clean(text)
        for typ,pat,end in [
            ('llama',r'<\|start_header_id\|>(user|assistant|system)<\|end_header_id\|>','<|eot_id|>'),
            ('im',r'<\|im_start\|>(user|assistant|system)\n','<|im_end|>'),
            ('plain',r'(?:^|\n)(User|Assistant|Human|System):[ \t]*','')]:
            matches=list(re.finditer(pat,s))
            if matches:
                break
        assert matches,'unknown template'
        assert clean(s[:matches[0].start()]) in ('','<|begin_of_text|>','<s>','<|endoftext|>'),'unknown prefix'
        parts=[]
        for i,m in enumerate(matches):
            sl=s[m.end():matches[i+1].start() if i+1<len(matches) else len(s)]
            content=sl.strip()
            if end:
                content=content.removesuffix(end).strip()
            role=m[1].lower()
            parts.append(('user' if role=='human' else role,content))
    system=None
    if parts and parts[0][0]=='system':
        system=parts[0][1]
        parts=parts[1:]
    assert len(parts)==2 and [r for r,v in parts]==['user','assistant'],'role pattern'
    assert parts[0][1]
    reply=parts[1][1]
    if column=='Q':
        shell='<think>\n\n</think>\n\n'
        assert typ=='im' and reply.startswith(shell)
        reply=reply[len(shell):].strip()
    if column=='W':
        shell='<|im_end|><|endoftext|>'
        assert typ=='im' and reply.endswith(shell)
        reply=reply[:-len(shell)].strip()
    return typ,parts[0][1],reply,system

def identify(row,column=None):
    items=row['text']
    assert isinstance(items,list) and len(items)==4,'four texts'
    parsed=[split(t,column) for t in items]
    assert len(set(p for typ,p,r,sys in parsed))==1,'prompt differs'
    assert len(set(t[3] for t in parsed))==1,'variable system within item'
    return (row['subset'],parsed[0][1],tuple(t[2] for t in parsed)),parsed[0][3]

def numeric(v):
    while isinstance(v,list):
        assert len(v)==1
        v=v[0]
    assert type(v) in (int,D) and D(v).is_finite()
    return D(v)


def policy(table):
    ids=[z[1] for z in table]
    if len(table)==1763 and len(set(ids))==1723 and all(str(i).isdigit() for i in ids):
        # Export indices except contiguous ten-row partition prefixes.
        # Validate their pattern independently of the full-content join.
        prefix=[]
        for part in EXPECTED:
            rows=[z for z in table if z[0][0]==part]
            assert all(int(r[1])==r[2] for r in rows[10:])
            first=[int(r[1]) for r in rows[:10]]
            assert first==list(range(first[0],first[0]+10))
            prefix.extend(first)
        assert len(set(prefix)) in (40,50)
        return 'export_index_with_repeats'
    if len(set(ids))==1:
        return 'constant'
    if all(str(z[1])==str(z[2]+shift) for z in table for shift in [0]):
        return 'index0'
    if all(str(z[1])==str(z[2]+1) for z in table):
        return 'index1'
    return 'shared'


def extract(k,other):
    parts,kept,model=columns(raw(k))
    assert model.split('/')[-1]==FILES[k][2]
    assert len(parts)==1865 and parts.count('Ties')==102
    assert Counter(z['subset'] for z in kept.values())=={s:e[0] for s,e in EXPECTED.items()}
    table=[]
    systems=set()
    for i,z in kept.items():
        assert type(z['id']) in (str,int) and numeric(z['num_correct'])==1
        ident,system=identify(z,k)
        systems.add(system)
        vals=tuple(map(numeric,z['scores']))
        assert len(vals)==4
        table.append((ident,z['id'],i,vals,numeric(z['results'])))
    assert len(systems)==1,'nonconstant system'
    assert policy(table)=='export_index_with_repeats'
    assert len(set(z[0] for z in table))==1763
    return table,dict(present=0 if None in systems else 7052,distinct_nonempty=len(systems-{None,''}),
                      within_question_mismatch=0,constant_within_column=True)

def join(tables,other):
    if other:
        triples=list(zip(*(sorted(t,key=lambda v:v[0]) for t in tables),strict=True))
        assert all(a[0]==b[0]==c[0] for a,b,c in triples)
        return sorted(triples,key=lambda t:t[0][2])
    maps=[{v[0]:v for v in t} for t in tables]
    assert maps[0].keys()==maps[1].keys()==maps[2].keys()
    return [tuple(m[v[0]] for m in maps) for v in tables[0]]

def load(other=False):
    items=[extract(k,other) for k in FILES]
    tables=[t for t,_ in items]
    triples=join(tables,other)
    assert all(a[1]==b[1] for a,b,c in triples)
    bad=[(a,c) for a,b,c in triples if a[1]!=c[1]]
    assert len(bad)==10 and len({a[0][0] for a,c in bad})==1
    assert len({int(c[1])-int(a[1]) for a,c in bad})==1
    assert all(sum(x[0][0]==c[0][0] and x[1]==c[1] for x in tables[2])==2 for a,c in bad)
    totals={s:[F(0)]*3 for s in EXPECTED}
    for j,t in enumerate(tables):
        for (s,_,_),uid,i,v,result in t:
            if other:
                score=F(0) if any(z>v[0] for z in v) else F(1,v.count(v[0]))
            else:
                score=F(int(v[0]==max(v)),v.count(max(v)))
            assert abs(score-F(result))<=F(1,10**8)
            totals[s][j]+=score
    assert all(tuple(totals[s])==e[1:4] for s,e in EXPECTED.items())
    prompts=Counter(z[0][0][1] for z in triples)
    assert len(prompts)==1762 and max(prompts.values())==2
    assert sum(len(set(a[0][2]))<4 for a,b,c in triples)==4
    return triples,dict(systems={k:m for k,(_,m) in zip(FILES,items)},anchors=totals,
                        clusters=len(prompts),max_size=2,duplicate_answer_questions=4,distinct_content=1763,
                        excess_ids_per_column=40,W_id_mismatches=len(bad),official_results=5289)
