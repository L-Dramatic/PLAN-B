"""No real trajectories required. Public mode skips the private tokenizer artifact."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path('src/026').resolve()))
from base import *
import selection as s
import independent as b
import stats as a

tests=[]
def confirm(name,condition):
    assert condition,name
    tests.append(name)

def refuse(name,fn,*args):
    try:
        fn(*args)
    except (ValueError,AssertionError,TypeError):
        tests.append(name)
        return
    raise AssertionError(name)

def example(step,q,flag,score,out='same'):
    return json.dumps(dict(question_key=q,input=q,output=out,step=step,uid=q,score=flag,
                           behavior_logp_mean=None,rollout_logp_mean=score,logp_mean=999),ensure_ascii=False).encode()

def suite(local):
    start=time.monotonic()
    disable_network()
    confirm('empty',s.scan([],False)[0]=={})
    refuse('empty side',s.choose,{'q':[[],[]]},{'q':'q'})
    for label in [-1,2,True,.5]:
        refuse('invalid '+str(label),s.scan,[(1,[example(1,'x',label,1)])],False)
    refuse('nonfinite',s.scan,[(1,[example(1,'x',1,math.inf)])],False)
    refuse('wrong step',s.scan,[(2,[example(1,'x',1,2)])],False)
    lines=[(1,[example(1,'汉',1,1),example(1,'a',0,0),example(1,'汉',1,1),
               example(1,'丙',1,1),example(1,'pure',1,1)]),
           (2,[example(2,'a',1,2),example(2,'汉',0,3),example(2,'汉',1,1),example(2,'丙',0,1),
               example(2,'a',0,5),example(2,'汉',0,2)])]
    pools,text,facts=s.scan(lines,False)
    confirm('duplicates retained and pure excluded',facts['duplicate_pos']==2 and len(pools['汉'][0])==3 and len(pools)==3)
    ranked,chosen,orders=s.choose(pools,text)
    confirm('step line ties and logp priority',chosen['T']['汉'][0][:3]==(1,1,1))
    confirm('later high score wins',chosen['T']['a'][1][:2]==(2,5))
    t,r,order=b.select({q:[{z[:2]:z.score for z in side} for side in pair] for q,pair in pools.items()},text)
    confirm('early and late pools, physical order, both shuffles',orders==order and all(
        [z[:2] for z in chosen[arm][q]]==other[q] for arm,other in [('T',t),('R42',r)] for q in pools))
    confirm('UTF-8',sorted(pools,key=str.encode)==['a','丙','汉'])
    refuse('zero prompt',cut,0,1,2048)
    for L in (2048,4096):
        for p in (1,768):
            for c in (0,L-p-1,L-p,L-2,L-1,L,L+1):
                assert (cut(p,c,L),*start_loss(p,c,L))==b.explicit(p,c,L)
    confirm('exact and excess by one',cut(768,1279,2048)=='F' and cut(768,1280,2048)=='P')
    confirm('u=L-1,L,L+1',[cut(10,c,2048) for c in (2046,2047,2048)]==['P','Z','Z'])
    confirm('only EOS missing',start_loss(768,1280)==(0,1))
    confirm('extra EOS even if present',cut(1,2047,2048)=='Z')
    lens={(1,1):10,(1,3):2047,(2,3):11,(2,2):2050,(2,6):0,(1,2):0,(2,1):2047,(2,5):0,(1,4):2047,(2,4):2047}
    records,details=a.calculate(pools,ranked,chosen,dict(a=768,汉=769,丙=1),lens,False)
    z={r['key']:r for r in records}
    confirm('768/769 cap',z['汉']['p']==z['a']['p']==768)
    confirm('opposite events',z['汉']['grid']['T']['FZ']==z['a']['grid']['T']['ZF']==1)
    confirm('both Z',z['丙']['grid']['T']['event']==0 and z['丙']['grid']['T']['ZZ']==1)
    confirm('repair success',z['汉']['eligible'] and z['汉']['grid']['fix']['FF']==1)
    confirm('repair fallback',not z['a']['eligible'] and z['a']['grid']['fix']['event']==1)
    confirm('degenerate S',z['丙']['stepsizes']==[1,1])
    for item in records:
        classes={k:b.explicit(item['p'],v,2048)[0] for k,v in lens.items()}
        for arm,pair in item['choices'].items():
            assert b.enumerate_pair(pair,classes)==item['grid'][arm]
            assert b.enumerate_loss(pair,{k:b.explicit(item['p'],v,2048)[1:] for k,v in lens.items()})==item['keep_start'][arm]
    confirm('U and S products',a.prob(z['汉']['grid']['U'])==a.F(1,2))
    a.aggregate(records,details)
    low,high,values,hashes=a.bootstrap(records,False)
    l,h,error=b.verify_boot(np.array([float(a.F(r['delta_num'],r['delta_den'])) for r in records]),values,hashes)
    confirm('10000 paired draws',max(abs(low-l),abs(high-h),error)<1e-8)
    for args,expected in [((9,6,1,0,0,0),2),((10,4.99,1,0,0,0),2),((10,5,0,0,0,0),3),
        ((10,5,1,10,0,0),3),((10,5,1,0,5.1,0),4),((10,5,1,0,5,.95),5),((10,5,1,0,5,.949),6)]:
        assert stage(*args)==expected
    tests.append('ordered gates incl equality')
    if local:
        budget()
        obj=tokenizer()
        samples=['  字符串\n','a','é😃','','<|endoftext|>','  x ']
        lengths=dict(s.batched(obj,list(enumerate(samples))))
        confirm('tokenizer singles and batches',all(lengths[i]==len(obj.encode(x,add_special_tokens=False).ids)
               for i,x in enumerate(samples)) and lengths[3]==0 and lengths[4]==1)
        assert not (R/'protocol.json').exists() and not (P/'access.jsonl').exists()
        dump(P/'tests.json',dict(ok=True,version=snapshot(),tests=tests,at=now(),seconds=time.monotonic()-start,
              peak=peak(),cpu=time.process_time()))
    print('Passed',len(tests),'synthetic checks')

if __name__=='__main__':
    suite(sys.argv[1:]==['--local'])
