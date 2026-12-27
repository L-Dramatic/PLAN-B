"""Four fixed requests; never accept metadata as template input."""
import re,random,unicodedata
from common import *
VIEWS='AGVE'
WORDS={
    'G':('Please provide a high-quality answer.','请给出一个高质量的回答。'),
    'V':('Please give a clear, accurate, and helpful response.','请给出一段清晰、准确且有帮助的回复。'),
    'E':('Please check and follow every explicit requirement above.','请逐项核对并遵守上述所有明确要求。')}
def normalize(s):
    return unicodedata.normalize('NFC',s.replace('\r\n','\n').replace('\r','\n')).strip()

def prompts(x):
    zh=int(bool(re.search('[\u4e00-\u9fff]',x)))
    return dict(A=x,G=WORDS['G'][zh],V=WORDS['V'][zh],E=x+'\n\n'+WORDS['E'][zh])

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

def review_tokens(t,x,y):
    zh=any(0x4e00<=ord(c)<=0x9fff for c in x)
    user=[x,('请给出一个高质量的回答。' if zh else 'Please provide a high-quality answer.'),
          ('请给出一段清晰、准确且有帮助的回复。' if zh else 'Please give a clear, accurate, and helpful response.'),
          x+'\n\n'+('请逐项核对并遵守上述所有明确要求。' if zh else 'Please check and follow every explicit requirement above.')]
    result=[]
    for q in user:
        messages=[{'role':'user','content':q},{'role':'assistant','content':y}]
        raw=t.apply_chat_template(messages,tokenize=False,add_generation_prompt=False)
        built=t.apply_chat_template(messages,tokenize=True,add_generation_prompt=False)
        assert built==t.encode(raw,add_special_tokens=False) and built[-1]!=151654 and built[-2]==151645
        result.append(built)
    return result
