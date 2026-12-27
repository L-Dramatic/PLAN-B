"""Invented text and directed toy preferences only."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path('src/030')))
from metrics import *
from project import group,fields,answer_fields,user,normalize,valid_length,prompts
from evaluate import graph,invert

def test():
    n=0
    def ok(v):
        nonlocal n
        assert v
        n+=1
    def reject(fn,*args):
        try:
            fn(*args)
        except (KeyError,AssertionError,ValueError,TypeError):
            ok(True)
        else:
            raise AssertionError('expected rejection')
    u=(3.,0.,2.,4.)
    v=(4.,2.,1.,2.)
    w=(2.,0.,-1.,1.)
    a=[u,v,w]
    rows,av,ind=score_group(a,[(0,1)])
    ok(rows[0]['margins']['A']==-1 and rows[0]['margins']['C']==1)
    ok(av['C']-av['A']==1 and ind==av)
    ok(av['M']==1 and av['Cp']==0)
    _,reverse,t=score_group(a,[(1,0)])
    ok(reverse['C']-reverse['A']==-1)
    _,ties,back=score_group([u,u],[(0,1)])
    ok(all(v==F(1,2) for v in ties.values()) and back==ties)
    ok(unique_edges([(0,1),(0,1),(2,0)],3)==[(0,1),(2,0)])
    for pairs in [[(0,1),(1,0)],[(1,1)],[(1,3)],[],[(-1,0)]]:
        reject(unique_edges,pairs,3)
    multi=score_group(a,[(0,1),(0,2),(1,2)])
    ok(len(multi[0])==3 and multi[1]==multi[2])
    ok(score_group([[x+7 for x in row] for row in a],[(0,1)])[1]==av)
    ok(score_group([w,v,u],[(2,1)])[1]==av)
    ok(integer_margins((1.,1.,0.,2.),(1.,1.,0.,2.))['C']==0)
    ok(integer_margins((1.,1.,1.,1.),(1.,1.+2**-22,1.,1.))['C']==F(1,2**22))
    toy=[dict(mean=avg,second=other,edges=rr) for rr,avg,other in [(rows,av,ind),multi]]
    result=compare(toy,'C','A')
    # Toy two has C(v)=C(w), so its last edge loses half a credit vs A.
    ok(result==compare(toy[::-1],'C','A') and result['delta']==F(175,3))
    ok(result['delta']!=F(75,2) and abs(result['se']-125/3)<1e-8)
    for args,k in [((2,2,1,True,1),5),((1,0,0,False,-1),2),((2,1,1,False,0),3),
                   ((2,2,0,True,1),3),((2,2,1,False,1),4),((2,2,1,True,0),4)]:
        ok(stop(*args)==k)
    def raw(x):
        return json.dumps(x).encode()
    def msg(role,s):
        return dict(role=role,content=s)
    ok(normalize(' e\u0301\r\nx  y ' )=='é\nx  y')
    ok(user([msg('system',''),msg('user',' toy ')])==' toy ')
    for data in [[msg('system','s'),msg('user','x')],[msg('assistant','x')],[msg('user','a'),msg('user','b')]]:
        ok(user(data) is None)
    ok(valid_length([0]*1536) and not valid_length([0]*1537))
    ok(prompts('x一')['G']=='请给出一个高质量的回答。')
    ok(prompts('x')['E']=='x\n\nPlease check and follow every explicit requirement above.')
    ok(prompts(' x ')['A']==' x ' and prompts('x')['V']=='Please give a clear, accurate, and helpful response.')
    example=dict(instruction_id='y',instruction_type='Single_Turn',instruction=[msg('user','toy')],
                 responses=[dict(response_id=9,response='a',labels=[1]),dict(response_id=3,response='b',labels=[0])],
                 preference_graph=[dict(chosen=dict(response_id=9),rejected=dict(response_id=3))])
    mock=dict(example,instruction_id='a',checklist='forbidden',preference_graph=[],responses=[])
    ok(group([raw(example),raw(mock)])[0][0][1][0][0]=='"a"')
    ok(group([raw(example)])==group([raw(dict(example,checklist='blocked',preference_graph=[],responses=[]))]))
    ok(answer_fields(raw(example['responses'][0]))==('9','a'))
    reject(prompts,'toy','labels')
    meta=dict(ids=['9','3'],order=[1,0],inverse=[1,0],start=0)
    ok(graph(fields(raw(example)),meta)[0]==[(0,1)])
    scores=[dict(logit=x.hex()) for seq in (v,u) for x in seq]
    ok(invert(meta,scores,dict(values=[exact(v),exact(u)]))==[list(u),list(v)])
    for q in toy:
        for e in q['edges']:
            e.update(labels='one',length='same')
    x=aggregate(toy*60)
    y=aggregate(list(reversed(toy*60)))
    ok(x[0][0]==y[0][0] and x[2]==y[2])
    print(n,'synthetic PASS')

if __name__=='__main__':
    test()
