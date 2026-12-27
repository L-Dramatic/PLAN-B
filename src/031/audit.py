"""Independent inverse scatter, pairwise covariance, direct leave-out and edge audit."""
from fractions import Fraction as R
from itertools import combinations
import math

def restore(meta,rows):
    offset=0
    out=[]
    for z in meta:
        inverse=z['inverse']
        n=len(inverse)
        assert z['start']==offset and sorted(inverse)==list(range(n))
        group=[]
        for i,j in enumerate(inverse):
            assert z['order'][j]==i
            length=z['original_lengths'][i]
            def parse(k):
                value=float.fromhex(rows[offset+4*j+k]['logit'])
                return R(*value.as_integer_ratio())
            group.append((length,parse(0),parse(1)))
        out.append(group)
        offset+=4*n
    assert offset==len(rows)
    return out

def sign(x):
    return (x>0)-(x<0)

def predict(data):
    work=[]
    for group in data:
        p=q=R()
        for (l,a,_),(m,b,_) in combinations(group,2):
            p+=(l-m)*(a-b)
            q+=(l-m)**2
        work.append((p/len(group)**2,q/len(group)**2))
    predictions=[]
    for i,group in enumerate(data):
        denom=sum(v[1] for j,v in enumerate(work) if i!=j)
        num=sum(v[0] for j,v in enumerate(work) if i!=j)
        b=R(num,denom) if denom else R()
        vals=[]
        tax=[]
        for length,raw,g in group:
            first=sum(x[0]<length for x in group)
            size=sum(x[0]==length for x in group)
            t=sum(sorted(x[2] for x in group)[first:first+size])/size
            tax.append(t)
            vals.append(dict(A=raw,B=raw-length*b,C=raw-g,D=raw-t,G=g))
        signs=[{k:sign(a[k]-c[k]) for k in a} for a,c in combinations(vals,2)]
        predictions.append(dict(P=work[i][0],Q=work[i][1],beta=b,zero=not denom,t=tax,values=vals,relation=signs))
    return predictions

def evaluate(group,pred,edges):
    used=set()
    results=[]
    for e in edges:
        u,v=e['pair']
        assert 0<=u<len(group) and 0<=v<len(group)
        key=frozenset((u,v))
        assert len(key)==2 and key not in used
        used.add(key)
        a,g=(R(e['margins'][k]) for k in 'AG')
        assert a==group[u][1]-group[v][1] and g==group[u][2]-group[v][2]
        diff=group[u][0]-group[v][0]
        m=dict(A=a,G=g,C=a-g,D=a-(pred['t'][u]-pred['t'][v]),B=a-diff*pred['beta'])
        h={k:R(1+sign(x),2) for k,x in m.items()}
        for k in 'AGC':
            assert m[k]==R(e['margins'][k]) and h[k]==R(e['credit'][k])==R(e['second'][k])
            assert m[k]!=0
        d=h['C']-h['A']
        assert (d!=0)==(sign(g)==sign(a) and g*g>a*a)
        # A correction picks u, a damage picks v.
        way={-1:'S',0:'T',1:'L'}[sign(diff*d)] if d else '-'
        length=['same','longer','shorter'][sign(diff)]
        assert length==e['length']
        results.append(dict(pair=(u,v),margins=m,credit=h,move=way,d=d,length=length))
    assert results
    return results

def recount(groups):
    summary=[]
    for g in groups:
        count=len(g)
        keys='AGCDB'
        total=dict.fromkeys(keys,R())
        net=dict.fromkeys('SLT',R())
        cells={x+y:0 for x in net for y in '+-'}
        layers={}
        shift=R()
        for edge in reversed(g):
            for k in keys:
                total[k]+=edge['credit'][k]/count
            length=edge['length']
            layers.setdefault(length,[]).append(edge['credit'])
            move=edge['move']
            if move!='-':
                cells[move+('+' if edge['d']==1 else '-')]+=1
                net[move]+=100*edge['d']/count
                shift+=R({'S':100,'L':-100,'T':0}[move],count)
        splits={l:{k:sum(c[k] for c in items)/len(items) for k in 'ACDB'} for l,items in layers.items()}
        summary.append(dict(m=count,mean=total,layers=splits,cells=cells,net=net,short_change=shift))
    return summary

def check_comparison(groups,result):
    l,r=result['left'],result['right']
    n=len(groups)
    d=[]
    mat=[[0]*3 for _ in range(3)]
    sums=[R(),R()]
    for g in groups:
        pair=[]
        for idx,k in enumerate((l,r)):
            codes=[sign(e['margins'][k])+1 for e in g]
            pair.append(R(sum(codes),2*len(g)))
            sums[idx]+=pair[-1]
        for e in g:
            mat[sign(e['margins'][r])+1][sign(e['margins'][l])+1]+=1
        d.append(pair[0]-pair[1])
    assert all(result[f'n{i}{j}']==mat[i][j] for i in range(3) for j in range(3))
    assert [result['left_sum'],result['right_sum']]==sums and result['N']==n
    assert result['sum_d']==sum(d) and result['sum_d2']==sum(x**2 for x in d)
    assert [result[k] for k in ['up','flat','down']]==[sum(sign(x)==i for x in d) for i in [1,0,-1]]
    av=sum(d)/n
    assert 100*av==result['delta']
    if 'B' in (l,r):
        assert result['se']==result['low']==result['high']=='NA'
        return 0
    se=math.sqrt(sum((100*(x-av))**2 for x in d)/(n-1)/n)
    error=max(abs(result['se']-se),abs(result['low']-(float(100*av)-se*1.96)),
              abs(result['high']-(float(100*av)+se*1.96)))
    assert error<=1e-8
    return error

def check_matched(groups,n,rows):
    active=[g for g in groups if {'longer','shorter'}<={e['length'] for e in g}]
    assert len(active)==n
    for name,vals in rows.items():
        sums=[R()]*4
        for g in active:
            for i,label in enumerate(['shorter','longer']):
                edges=[e for e in g if e['length']==label]
                for e in edges:
                    val=e['credit'][name[0]]
                    if len(name)==2:
                        val-=e['credit'][name[1]]
                    sums[i]+=val/len(edges)
                    sums[2]+=val/(2*len(edges))
                    rate=val if i else int(len(name)==1)-val
                    sums[3]+=rate/(2*len(edges))
        assert tuple(x/n for x in sums)==vals
