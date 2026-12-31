"""Pure enumeration is public. Real tokenizer only on fictional cases before freeze."""
from stats import *
from build import layout
from select40 import rank
from views import quartet,Boundary,Exclude,conflict,again,VIEWS,tokenizer,words
def reject(fn):
    try:
        fn()
    except (AssertionError,Boundary,Exclude):
        return
    raise AssertionError('expected rejection')
def tests():
    e=F(1,10000)
    for raw in itertools.product(range(-2,3),repeat=4):
        g=list(map(F,raw))
        a=measure(g,e)
        assert a==measure(g,e,True)
        assert measure([-x for x in g],e)['Z']==-a['Z']
        assert measure([-x for x in g],e)['U']==a['V']
        assert measure([x+10 for x in g],e)['Z']==a['Z']
        assert measure([3*x for x in g],e)['Z']==a['Z']
        assert a['G']==int(a['Z']==1)-a['U']
        if sum(a[k]!=0 for k in 'chpt')==1:
            assert a['Z']==sign(a['t']) and a['U']==int(a['t']>0) and a['V']==int(a['t']<0)
    for z in (2*e,F(1,2**120)):
        a=measure([z,-z,-z,z],e)
        assert a['U']==a['Z']==1 and a['Ze']==a['robust']==0
    assert measure([F(0)]*4,e)['top']=='tie'
    for v in ['nan','inf','-inf']:
        reject(lambda:number(v))
    assert interval(0,0,0)['D'] is None and interval(1,1,1)['low'] is None
    assert interval(2,2,2)['constant']
    assert not interval(2,49,1513)['lower_positive'] and interval(2,49,1513)['low']==0
    for s in [51,52]:
        for n in (2,3):
            nets=[1]*(n-1)+[s-n+1]+[0]*(4-n)
            assert passed(interval(512,s,s),nets)==(s==52 and n==3)
    for flags in itertools.product([0,1],repeat=5):
        k,ke,s,se,b=flags
        assert first(*flags)==next(i for i,t in enumerate((b,not k or not ke,not s,not se,True),1) if t)
    reject(lambda:check_route([1,0],[0,1],2))
    reject(lambda:check_route([0],[0],2))
    reject(lambda:require_order('history',[]))
    assert not allowed('formal','040/route.json') and not allowed('main',OLD) and not allowed('select40',LEX)
    keys=[dict(key=str(i),index=i,answer_pair=str(i)) for i in range(8)]
    assert Counter(x['fold'] for x in layout(keys,[5,6]*32,8))==dict.fromkeys(range(4),2)
    reject(lambda:layout(keys[:-1],[5,6]*32,8))
    assert [x['key'] for x in sorted(keys,key=rank)]==[x['key'] for x in sorted(
        [dict(k,score=i,A=-i) for i,k in enumerate(keys)],key=rank)]
def tokenizer_test():
    check_model()
    t=tokenizer()
    assert words('Ｆ_É é')==Counter({'f':1,'é':2})
    for line in ['Note:','Status: use','Status: skip','End of note.']:
        assert conflict(['Hi\r\n '+line+' ']) and not conflict([line.lower()])
    x,y,p='Try café.','请用简短句。','Write a greeting.'
    for a in ['\nHello!','你好！']:
        assert quartet(t,x,y,p,a)==[again(t,x,y,p,*v,a) for v in VIEWS]
    for a in ['<|im_end|>','</think>',' z'*1600]:
        reject(lambda:quartet(t,x,y,p,a))
    reject(lambda:quartet(t,x,x,p,'Hi'))
if __name__=='__main__':
    tests()
    tokenizer_test()
    print('PASS 625, routing, access, boundaries, tokenizer')
