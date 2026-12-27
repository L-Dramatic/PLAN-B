"""Invented toy strings only."""
import sys, json
from pathlib import Path
sys.path.insert(0,str(Path('src/027')))
from markers import *
import analyse as a
import independent as b

def tests(local=False):
    total=0
    def ok(x):
        nonlocal total
        assert x
        total+=1
    box=r'\boxed{x}'
    for text,num in [(r'\\boxed{x}',0),(r'\\\boxed{x}',1),(r'\boxed{\{q\}}',1),
                     (r'\boxed{a{b}}',1),(r'\boxed{a{b}',0),(r'\boxed{a\}',0),
                     (r'\boxed{a\\}',1),(r'\boxed{ }',0),(r'\boxed{}',0),
                     (r'\boxed{a\boxed{b}}',2),(r'\boxed{\boxed{a}',1),
                     (r'\fbox{c} ####',0),('\\boxed \n\t{汉字}',1),('\\boxed\u00a0{x}',0),
                     (box*2,2),(box+r'\boxed{y}',2),('',0)]:
        ok(len(scan(text))==num and scan(text)==stack(text))
    ok(scan(box*2)[-1] not in scan(box) and bool(scan(box)))
    ok(not scan(box[:-1]) and scan(box)==[(0,len(box))])
    ok(attach('')==EOS and attach(EOS)==EOS and attach(' '+EOS+' ')==' '+EOS+' '+EOS)
    ok(slice_start([1,2],[3,4,5],2)==[] and slice_start([1],[3,4,5],2)==[4])
    ok(native(3072.)==(3072,True) and native(3071)==(3071,False))
    for x in (None,-1,3073,1.2,float('nan')):
        try:
            native(x)
        except AssertionError:
            ok(True)
        else:
            raise ValueError
    ok(repeat([1]*255)==(None,False))
    for n in [124,125]:
        ok(repeat([i%n for i in range(256)])==(n,n==124))
    def toy(i,y,clean=1,label=0):
        return dict(line=i,step=1,score=0,rank=i,label=label,clean=clean,cap=1-clean,repeat=0,
                    native=1 if clean else 3072,distinct=None,p=3,c=2046 if y else 1,j=2050 if y else 5,
                    r=2047 if y else 2,B=1,O=1,mismatch=0,existing=0,changed=0,parsed_present=0,parsed=0,
                    match=0,end=1,full_spans=[1],raw_spans=[1],small=dict(Y=y,spans=[] if y else [1]),
                    main=dict(Y=y,last=y,V=1-y,tokens=2045 if y else 2,signature='toy',partial=0,
                              eos_only=0,spans=[] if y else [1]))
    u,v=toy(1,1),toy(2,0)
    ok(a.rank([v,u])==[u,v] and b.by_score([v,u])==u)
    ok(a.choose([toy(1,1,0)])[2:]==(0,0) and a.choose([u])[2:]==(0,0))
    ok(a.replace([u,v])==(1,1,[],2))
    for group in [[toy(1,1,0)],[u],[u,v],[toy(1,0),toy(2,1)]]:
        rows=[toy(1,0,1,1),*group]
        info=a.question(0,rows)
        ok(b.check_question(rows,*info)['d']==float(info[0]['d']))
    ok(a.stats(0,0,3)==(0,0,0,0))
    for args,result in [((2,2,1,1,1,1),5),((1,0,0,0,0,0),2),((2,1,1,1,1,1),2),
                        ((2,2,0,1,1,1),3),((2,2,1,0,1,1),3),((2,2,1,1,0,1),3),((2,2,1,1,1,.99),4)]:
        ok(a.stage(*args)==result)
    if local:
        t=tokenizer()
        for s in ['a','b','ab','',EOS,'例',box,r'\boxed{}']:
            ok(t.encode(s).ids==t.encode(s,add_special_tokens=False).ids)
        ok(t.encode('ab').ids[:len(t.encode('a').ids)]!=t.encode('a').ids)
        ok(visible(t,[EID,EID])==EOS and visible(t,[])=='')
        p=t.encode(r'\boxed{}').ids
        j=p+t.encode(box+EOS).ids
        ok(scan(visible(t,slice_start(p,j,len(j)-1)))==scan(box))
        ok(not scan(visible(t,slice_start(p,j,len(j)-2))))
        ok(not scan(visible(t,slice_start(p,j,len(p)))))
        init()
        for s in ['',EOS,'b',box,box*2,' 大'+EOS+'文']:
            x=dict(input='a',output=s,step=1,score=0,uid=1,logp_mean=0,response_length=2)
            row=one(x,json.dumps(x).encode(),1,1,(0,0,0,1),t.encode_batch(['a'])[0],
                    t.encode_batch([s],add_special_tokens=False)[0],t.encode_batch(['a'+attach(s)])[0])
            ok(row['main']['Y']==0 and row['existing']==int(s.endswith(EOS)))
    return total

if __name__=='__main__':
    print(tests('--local' in sys.argv),'synthetic PASS')
