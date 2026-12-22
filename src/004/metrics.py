"""Primary per-question exact accounting."""
from collections import Counter
from fractions import Fraction as Q
from math import lcm
from storage import require


def cross(iv,lv,oi,ol):
    n = len(iv)
    k = n*(n-1)
    a,b = sum(lv),sum(iv)
    i,j = sum(oi),sum(ol)
    x = Q(i*a-sum(u*v for u,v in zip(oi,lv)),k)
    y = Q(j*b-sum(u*v for u,v in zip(ol,iv)),k)
    p = Q(i*j-sum(u*v for u,v in zip(oi,ol)),k)
    return [x-y,Q(a,n)-x,y-Q(b,n),p,Q(j,n)-p,Q(i,n)-p,1+p-Q(i+j,n)]


def enumeration(iv,lv,oi,ol):
    n = len(iv)
    total = [0]*7
    for t in range(n):
        for s in range(n):
            if s==t:
                continue
            c = [(1,1),(0,1),(1,0),(0,0)].index((oi[t],ol[s]))
            total[3+c] += 1
            if c<3:
                total[c] += lv[s]-iv[t]
    return [Q(v,n*(n-1)) for v in total]


def summarize(rows,small):
    n = len(rows)
    scale = lcm(*(max(1,r[m+'_top']) for r in rows for m in 'MIPLCTE'))
    oi,ol = [[r[m+'_O'] for r in rows] for m in 'IL']
    result = {}
    for rule in 'UF':
        metrics = {}
        strata = Counter()
        ties = Counter()
        accum = {}
        for k,r in enumerate(rows):
            scores = {m:scale*r[m+'_F'] if rule=='F' else
                      scale*r[m+'_in']//max(1,r[m+'_top']) for m in 'MIPLCTE'}
            vals = {a+'-'+b:scores[a]-scores[b] for a,b in
                    ['IM','PI','LP','LI','CL','LM','CM','CI','TL','ET','CE']}
            vals['D'] = vals['L-I']-vals['C-L']
            require(vals['C-M']==sum(vals[x] for x in ['I-M','P-I','L-P','C-L'])
                    and vals['C-L']==vals['T-L']+vals['E-T']+vals['C-E'],'vote identity')
            i,l = oi[k],ol[k]
            edge = vals['L-I']
            require(edge==i*l*edge+(1-i)*l*scores['L']-i*(1-l)*scores['I']
                    ==(l-i)*scale+(i*scale-scores['I'])-(l*scale-scores['L']),'coverage identity')
            label = str(i)+str(l)
            strata[label] += edge
            ties[str(r['L_tie'])] += vals['C-L']
            for name,v in (scores|vals).items():
                accum.setdefault(name,[]).append(v)
        for name,v in accum.items():
            metrics[name] = [Q(sum(v),scale),Q(sum(x for x in v if x>0),scale),
                             Q(sum(x*x for x in v),scale*scale)]
        ix,lx = accum['I'],accum['L']
        x = cross(ix,lx,oi,ol)
        if small:
            args = [a[:12] for a in (ix,lx,oi,ol)]
            require(cross(*args)==enumeration(*args),'small pairs')
        require(sum(x[:3])==metrics['L-I'][0]*scale/n,'off diagonal')
        result[rule] = dict(metrics=metrics,cross=[v/scale for v in x[:3]]+x[3:],
                            paired=[Q(strata[c],scale) for c in ['11','01','10','00']],
                            ties=[Q(ties[k],scale) for k in '01'],
                            blocks=[Q(sum(accum['L-I'][j:j+500]),scale) for j in range(0,n,500)])
    return result


def judge(items):
    def test(key,rule='U'):
        return [v[rule]['metrics'][key][0]/2000 for v in items]
    def all_drops(x):
        total = sum(x)
        return [total]+[total-y for y in x]
    flags = all_drops(test('L-I'))+[sum(test('L-I','F')),sum(test('L-M'))]
    flags += [sum(v['U']['blocks'][j] for v in items) for j in range(4)]
    main = 1 if min(flags)>0 else -1 if max(flags)<0 else 0
    s = all_drops([v['U']['paired'][0]/2000 for v in items])
    x = all_drops([v['U']['cross'][0] for v in items])
    return [main,int(main==1 and min(s+x)>0),int(min(all_drops(test('D')))>0 and sum(test('D','F'))>0)]
