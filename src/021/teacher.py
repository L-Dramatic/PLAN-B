from select21 import *
from fractions import Fraction as F

def compare(values,sizes):
    result={}
    for label,i,j in EDGES:
        a,b=sizes[i],sizes[j]
        v=values[j][0]-values[i][0]
        raw=sign(values[j][2]-values[i][2])
        result.update({label+'R':sign(v),label+'N':sign(values[j][1]-values[i][1]),
                       label+'S':sign(a-b),label+'ratio':str(F(abs(a-b),min(a,b))),
                       label+'gap':round(abs(v)),label+'flip':int(raw!=sign(v)),label+'reverse':int(raw*sign(v)<0)})
    return result

if __name__=='__main__':
    guard('sample')
    assert read(P/'material.json')['K']>=32
    slots,chosen,src=load('selection.bin')
    inputs=[v for _,v in sorted(zip(load('order.bin'),load('tokens.bin'),strict=True))]
    values=[None]*len(inputs)
    for s in sorted(set(loc[0] for loc,j in src)):
        for k,(col,) in batches(s,True):
            for i in range(16):
                n=src.get(((s,k),i))
                if n is None:
                    continue
                row=col[i]
                assert row.is_valid and not row.values.null_count
                a=row.values.to_numpy().astype('float64')
                assert len(a)==len(inputs[n][1])//4 and np.isfinite(a).all() and a.max()<=1e-5
                u=[int(z) for z in np.rint(a*1e6)]
                assert u==[round(x*1e6) for x in a.tolist()]
                values[n]=(F(sum(u),len(a)),F(sum(u[:-1]),len(a)-1),math.fsum(a)/len(a))
    action=[]
    for n in range(0,len(inputs),3):
        action.append(compare(values[n:n+3],[len(y)//4 for x,y in inputs[n:n+3]]))
    dump('scores.bin',values)
    save(P/'actions.json',action)
    lock('teacher',['scores.bin','actions.json','teacher.access'],'sample')
    print('locked',len(action))
