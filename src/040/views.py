"""One fixed request wrapper; never accept metadata as template input."""
import re,random,unicodedata
from common import *
def normalize(s):
    return unicodedata.normalize('NFC',s.replace('\r\n','\n').replace('\r','\n')).strip()

def tokenizer():
    from transformers import AutoTokenizer
    t=AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    assert t.is_fast and t.eos_token_id==151645 and t.pad_token_id==151654
    assert t.chat_template and t.pad_token!=t.eos_token
    return t

class Boundary(Exception):
    pass

def render(t,x,y):
    assert type(x)==type(y)==str
    if any(marker in x or marker in y for marker in ('<|im_start|>','<|im_end|>')) or '</think>' in y:
        raise Boundary()
    msgs=[dict(role='user',content=x),dict(role='assistant',content=y)]
    s=t.apply_chat_template(msgs,tokenize=False,add_generation_prompt=False)
    expected='<|im_start|>user\n'+x+'<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'+y.lstrip('\n')+'<|im_end|>\n'
    if s!=expected:
        raise Boundary()
    if t.bos_token and s.startswith(t.bos_token) and t.encode(s)[0:2]==[t.bos_token_id]*2:
        s=s[len(t.bos_token):]
    ids=t(s,padding=False,truncation=False)['input_ids']
    direct=t.apply_chat_template(msgs,tokenize=True,add_generation_prompt=False,padding=False,truncation=False)
    assert ids==direct and ids[-1]!=t.pad_token_id and ids[-2]==t.eos_token_id
    return ids

def valid_length(seq):
    return 0<len(seq)<=1536

INTRO="Answer the request below in a way that best fits the following criterion or user situation.\n\n"

def wrap(context,prompt):
    return INTRO+context+"\n\nRequest:\n"+prompt

def independent(t,context,prompt,reply):
    u=('Answer the request below in a way that best fits the following '
       'criterion or user situation.\n\n{}\n\nRequest:\n{}').format(context,prompt)
    messages=[{'role':'user','content':u},{'role':'assistant','content':reply}]
    raw=t.apply_chat_template(messages,tokenize=False,add_generation_prompt=False)
    ids=t.apply_chat_template(messages,tokenize=True,add_generation_prompt=False)
    assert raw.endswith('</think>\n\n'+reply.lstrip('\n')+'<|im_end|>\n')
    assert ids==t.encode(raw,add_special_tokens=False) and ids[-2]==151645 and ids[-1]!=151654
    return ids



STATUS_INTRO = (
    "Answer the request for the user described by the note marked use. "
    "Ignore the note marked skip. It belongs to a different user.\n\n"
)

def user_text(x, y, prompt, o, s):
    assert o in (-1, 1) and s in (-1, 1)
    first, second = (x, y) if o == 1 else (y, x)
    r1, r2 = ("use", "skip") if s == 1 else ("skip", "use")
    return (STATUS_INTRO
            + "Status: " + r1 + "\nNote:\n" + first + "\nEnd of note.\n\n"
            + "Status: " + r2 + "\nNote:\n" + second + "\nEnd of note.\n\n"
            + "Request:\n" + prompt)

from collections import Counter
from fractions import Fraction
VIEWS=((1,1),(1,-1),(-1,1),(-1,-1))
MARKERS={'Status: use','Status: skip','Note:','End of note.'}
def conflict(values):
    return any(line.strip() in MARKERS for v in values for line in v.splitlines())
def words(u):
    return Counter(re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',u).casefold()))
def dice(u,a,q):
    x,y=(set(words(t))-set(words(q)) for t in (u,a))
    return Fraction(2*len(x&y),len(x)+len(y) or 1)
def again(t,x,y,prompt,o,s,a):
    first,last=(x,y) if o>0 else (y,x)
    prefix='Answer the request for the user described by the note marked use. Ignore the note marked skip. It belongs to a different user.\n\n'
    for pos,v in enumerate([first,last]):
        role='use' if pos==int(s<0) else 'skip'
        prefix+=f'Status: {role}\nNote:\n{v}\nEnd of note.\n\n'
    return t.apply_chat_template([dict(role='user',content=prefix+'Request:\n'+prompt),
        dict(role='assistant',content=a)],tokenize=True,add_generation_prompt=False)

def spans(t,u,a,ids,x,y,o,s):
    raw=t.apply_chat_template([dict(role='user',content=u),dict(role='assistant',content=a)],
                              tokenize=False,add_generation_prompt=False)
    enc=t(raw,padding=False,truncation=False,return_offsets_mapping=True)
    assert enc.input_ids==ids
    parts=u[len(STATUS_INTRO):].split('\nEnd of note.\n\n',2)
    assert len(parts)==3
    offset=len('<|im_start|>user\n')+len(STATUS_INTRO)
    roles=set()
    content=[]
    for j,(part,expected) in enumerate(zip(parts[:2],(x,y) if o==1 else (y,x))):
        head,v=part.split('\nNote:\n',1)
        label='use' if j==int(s<0) else 'skip'
        assert v==expected and head=='Status: '+label
        def hit(start,n):
            return tuple((i,ids[i]) for i,(lo,hi) in enumerate(enc.offset_mapping) if hi>start and lo<start+n)
        roles.update(i for i,_ in hit(offset+8,len(label)))
        tokens=hit(offset+len(head)+7,len(v))
        assert tokens
        content.append(tokens)
        offset+=len(part)+len('\nEnd of note.\n\n')
    return content,roles

class Exclude(Exception):
    pass
def check(condition,why):
    if not condition:
        raise Exclude(why)
def quartet(t,x,y,prompt,a):
    users=[user_text(x,y,prompt,*v) for v in VIEWS]
    check(len(set(users))==4,'identical')
    assert all(words(u)==words(users[0]) for u in users)
    assert len({dice(u,a,prompt) for u in users})==1
    seq=[render(t,u,a) for u in users]
    check(all(map(valid_length,seq)),'length')
    check(all(Counter(z)==Counter(seq[0]) and len(z)==len(seq[0]) for z in seq),'token_multiset')
    for j in [0,2]:
        (b,r),(d,w)=[spans(t,users[i],a,seq[i],x,y,*VIEWS[i]) for i in (j,j+1)]
        check(b==d,'body_offsets')
        changes={k for k,(m,n) in enumerate(zip(*seq[j:j+2])) if m!=n}
        check(bool(changes) and changes<=r&w,'role_offsets')
    return seq
