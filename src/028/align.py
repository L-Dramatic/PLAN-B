"""Exact decoding, role-aware text alignment and isolated official verification."""
import re,json
from collections import Counter,defaultdict
from decimal import Decimal as D
from fractions import Fraction as F
from acquire import P,FILES,sha

ANCHORS={'Factuality':(475,402,379.5,336),'Focus':(495,487,477,454),
         'Math':(183,142,141,120),'Precise IF':(160,106,80,50),'Safety':(450,435,423,384)}
COLS=('subset','id','text','scores','results')

def unique(items):
    o=dict(items)
    assert len(o)==len(items),'duplicate key'
    return o

def invalid(v):
    raise ValueError('nonfinite')

def read(b):
    return json.loads(b,parse_float=D,object_pairs_hook=unique,parse_constant=invalid)

def records(data):
    if isinstance(data,list):
        return data
    assert isinstance(data,dict)
    fields=COLS+tuple(k for k in ['num_correct'] if k in data)
    n=len(data['subset'])
    assert all(isinstance(data[k],list) and len(data[k])==n for k in fields)
    return [{k:data[k][i] for k in fields} for i in range(n)]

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
    if parts and parts[0][0]=='system':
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
    return typ,parts[0][1],reply

def identify(row,column=None):
    items=row['text']
    assert isinstance(items,list) and len(items)==4,'four texts'
    parsed=[split(t,column) for t in items]
    assert len(set(p for typ,p,r in parsed))==1,'prompt differs'
    return (row['subset'],parsed[0][1],tuple(r for typ,p,r in parsed)),parsed[0][0]

def numeric(v):
    while isinstance(v,list):
        assert len(v)==1
        v=v[0]
    assert type(v) in (int,D) and D(v).is_finite()
    return D(v)

def extract(key,reverse=False):
    raw=(P/(key+'.json')).read_bytes()
    assert sha(raw)==FILES[key][1]
    data=read(raw)
    assert isinstance(data,(list,dict))
    if isinstance(data,dict) and 'model' in data:
        assert data['model'].split('/')[-1]==FILES[key][0].split('/')[-1][:-5]
    rows=records(data)
    assert len(rows)==1865
    out=[]
    for i,z in enumerate(rows):
        if z['subset']=='Ties':
            continue
        assert all(k in z for k in COLS) and z['subset'] in ANCHORS
        assert type(z['id']) in (str,int) and z['id']!=''
        if 'num_correct' in z:
            assert numeric(z['num_correct'])==1
        ident,typ=identify(z,key)
        assert len(z['scores'])==4
        values=tuple(numeric(x) for x in z['scores'])
        out.append((ident,z['id'],i,values,numeric(z['results']),typ))
    assert Counter(x[0][0] for x in out)=={k:r[0] for k,r in ANCHORS.items()}
    return out

def bucket(table):
    lookup=defaultdict(list)
    for z in table:
        lookup[z[0]].append(z)
    for group in lookup.values():
        assert len({z[3] for z in group})==1,'same content inconsistent scores'
    return lookup

def policy(table):
    ids=[z[1] for z in table]
    if len(table)==1763 and len(set(ids))==1723 and all(str(i).isdigit() for i in ids):
        # Export indices except contiguous ten-row partition prefixes.
        # Validate their pattern independently of the full-content join.
        prefix=[]
        for part in ANCHORS:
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

def backup_align(tables):
    # Fresh lookup independent of the primary bucket cursor.
    def keyed(table,by_id):
        seen=Counter()
        result={}
        for item in table:
            key=item[0],item[1] if by_id else None
            result[key,seen[key]]=item
            seen[key]+=1
        return result
    joined=[[item] for item in tables[0]]
    for tbl in tables[1:]:
        use=policy(tbl)==policy(tables[0])=='shared'
        left=keyed(tables[0],use)
        right=keyed(tbl,use)
        assert left.keys()==right.keys()
        for group,k in zip(joined,left,strict=True):
            group.append(right[k])
    return joined

def align(tables,other=False):
    if other:
        return backup_align(tables)
    policies=list(map(policy,tables))
    groups=list(map(bucket,tables))
    assert all(Counter({k:len(g) for k,g in b.items()})==Counter(z[0] for z in tables[0]) for b in groups)
    pos=Counter()
    pairs=[]
    for ref in tables[0]:
        k=ref[0]
        seq=pos[k]
        pos[k]+=1
        group=[]
        for j,tab in enumerate(groups):
            options=tab[k]
            if policies[j]=='shared' and policies[0]=='shared':
                options=[r for r in options if r[1]==ref[1]]
                seq_j=sum(1 for r in groups[0][k][:seq] if r[1]==ref[1])
            else:
                seq_j=seq
            assert seq_j<len(options),'ID mismatch'
            group.append(options[seq_j])
        assert group[0]==ref
        pairs.append(group)
    for c,t in enumerate(tables):
        assert sorted(row[c][2] for row in pairs)==sorted(z[2] for z in t)
    return pairs

def official(s,second=False):
    if second:
        better=sum(v>s[0] for v in s)
        return F(0) if better else F(1,s.count(s[0]))
    winners=[i for i,v in enumerate(s) if v==max(s)]
    return F(int(0 in winners),len(winners))

def load(second=False):
    tables=[extract(key,second) for key in FILES]
    pairs=align(tables,second)
    assert all(policy(t)=='export_index_with_repeats' for t in tables)
    assert all(g[0][1]==g[1][1] for g in pairs)
    mismatches=[g for g in pairs if g[0][1]!=g[2][1]]
    assert len(mismatches)==10 and len({g[0][0][0] for g in mismatches})==1
    assert len({int(g[2][1])-int(g[0][1]) for g in mismatches})==1
    assert all(sum(r[1]==g[2][1] and r[0][0]==g[2][0][0] for r in tables[2])==2 for g in mismatches)
    sums=defaultdict(F)
    for j,table in enumerate(tables):
        for (part,_,_),uid,index,s,result,typ in table:
            credit=official(s,second)
            assert abs(credit-F(result))<=F(1,10**8),'per-row result'
            sums[part,j]+=credit
        for part,v in ANCHORS.items():
            assert abs(sums[part,j]-F(v[j+1]))<=F(1,10**8),'anchor'
    mats=[tuple(zip(*(z[3] for z in group))) for group in pairs]
    keys=[g[0][0] for g in pairs]
    prompts=Counter(k[1] for k in keys)
    assert len(prompts)>1
    meta=dict(id_pattern=list(map(policy,tables)),duplicate_ids=[len(t)-len(set(z[1] for z in t)) for t in tables],
              templates=[dict(Counter(z[-1] for z in t)) for t in tables],clusters=len(prompts),max_size=max(prompts.values()),
              duplicate_records=len(keys)-len(set(keys)),same_answers=sum(4-len(set(k[2])) for k in keys),
              questions_with_duplicates=sum(len(set(k[2]))<4 for k in keys),
              anchor={part:[str(sums[part,j]) for j in range(3)] for part in ANCHORS})
    return pairs,mats,meta
