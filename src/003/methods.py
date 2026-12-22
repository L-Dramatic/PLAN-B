from collections import Counter
from fractions import Fraction as Q

NA = 'NA'


def deterministic(pairs):
    order = list(dict.fromkeys(x for xy in pairs for x in xy))
    p = Counter(x for x,y in pairs)
    r = Counter(y for x,y in pairs)
    d = Counter(x for x,y in pairs if x==y)
    c = {x:p[x]+r[x] for x in order}
    scores = dict(L=c,C={x:c[x]+6*d[x] for x in order},
                  E={x:len(pairs)*c[x]+6*p[x]*r[x] for x in order})
    tops = {k:[x for x in order if v[x]==max(v.values())] for k,v in scores.items()}
    return order,p,r,d,scores,tops


def evaluate(pairs,g,engine):
    labels,p,r,d,scores,tops = deterministic(pairs)
    n = len(pairs)
    z = dict(groups=n,agree=sum(d.values()),distinct=len(labels),empty=int(not n),
             absent=int(g not in labels),no_wrong=int(all(a==g for a in labels)))
    for m,top in tops.items():
        z[m+'_top'] = len(top)
        z[m+'_in'] = int(g in top)
        z[m+'_U'] = Q(int(g in top),len(top) or 1)
        z[m+'_F'] = Q(int(top and top[0]==g) if top else 0)
    z['RND_U'],z['RND_F'],hist = engine.solve(labels,p,r,g)
    for a,b in [('L','C'),('C','E'),('L','E')]:
        z[a+b+'_change'] = int(tops[a][:1]!=tops[b][:1])
        z[a+b+'_set_change'] = int(set(tops[a])!=set(tops[b]))
    z['category'] = ('unchanged' if not z['LC_change'] else 'G' if z['C_F']
                     else 'H' if z['L_F'] else 'wrong_diff')
    z['cg'] = p[g]+r[g]
    z['dg'] = d[g]
    z['both_unique'] = int(len(tops['L'])==len(tops['C'])==1)
    for key in ('cb','db','cw','dw','same_rival','ML','MC','J','H_type'):
        z[key] = NA
    if not z['absent'] and not z['no_wrong']:
        errors = [x for x in labels if x!=g]
        b = max(errors,key=scores['L'].get)
        w = max(errors,key=scores['C'].get)
        z.update(cb=scores['L'][b],db=d[b],cw=scores['L'][w],dw=d[w],same_rival=int(b==w),
                 ML=z['cg']-scores['L'][b],J=scores['C'][w]-scores['C'][b])
        z['MC'] = z['ML']+6*(z['dg']-z['db'])-z['J']
        if z['category']=='H':
            key = lambda a:(scores['C'][a],-labels.index(a))
            z['H_type'] = 'other' if key(g)>key(b) else 'original'
    for m in ('L','C'):
        z[m+'_share'] = Q(scores[m].get(g,0),sum(scores[m].values())) if n else NA
    return z,dict(labels=labels,scores=scores,tops=tops,hist=hist)
