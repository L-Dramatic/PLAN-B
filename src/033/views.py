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
