"""Primary admission, single-stream simulation and integer votes."""
import json
import math
from collections import Counter
from random import Random
from storage import require

REASONS = ('missing','null','parse','answer_type','bad_cost','nonpositive')


def status(x):
    if not isinstance(x,list) or len(x)<2:
        return 'missing',None
    cost = x[1] if type(x[1]) in (int,float) and math.isfinite(x[1]) else None
    if x[0] is None:
        return 'null',cost
    if x[0]=='PARSE_FAILED':
        return 'parse',cost
    if type(x[0]) not in (int,str,float):
        return 'answer_type',cost
    if cost is None:
        return 'bad_cost',cost
    return ('ok' if int(cost)>0 else 'nonpositive'),cost


def admit(first,second):
    indexes = []
    for data in (first,second):
        index = {}
        for line in data.splitlines():
            rec = json.loads(line)
            key = rec['problem_num']
            require(type(key) is int and key not in index,'unique int key')
            index[key] = rec
        indexes.append(index)
    init,regen = indexes
    require(init.keys()==regen.keys(),'key mismatch')
    result = {}
    for key in sorted(init):
        left,right = init[key],regen[key]
        g = left['gold_answer']
        require(type(g) is str and g==right['gold_answer'],'gold')
        orig = left['all_answers']
        seqs = right['regen_answers']
        require(len(orig)==len(right['all_answers']) and len(seqs)<=len(orig),'parent length')
        V,W = {},{}
        a = Counter(slots=len(orig),missing_arrays=len(orig)-len(seqs))
        reasons = []
        for j,parent in enumerate(orig):
            require(parent[:2]==right['all_answers'][j][:2],'parent identity',key,j)
            run = seqs[j] if j<len(seqs) else []
            require(type(run) is list and len(run)<=3,'shape')
            a['arity'+str(len(run))] += 1
            r = run[0] if run else None
            if r and len(r)>=7 and all(v is not None for v in r[4:7]):
                require(all(type(v) is int and v>=0 for v in r[4:7]) and r[4]==r[5]+r[6],
                        'length conservation',key,j)
                a['conserved'] += 1
            else:
                a['metadata_missing'] += 1
            ps,pc = status(parent)
            rs,rc = status(r)
            reasons.append([ps,rs])
            for name,x,c in [('p',parent,pc),('r',r,rc)]:
                a[name+'_fractional'] += int(c is not None and c!=int(c))
                a[name+'_nonstring'] += int(bool(x) and type(x[0]) is not str)
                a[name+'_unknown_cost'] += int(c is None)
                a[name+'_nonpositive'] += int(c is not None and int(c)<=0)
            if ps=='ok':
                V[j] = [str(parent[0]),int(pc)]
            if ps==rs=='ok':
                W[j] = [str(r[0]),int(rc)]
            else:
                a['drop_'+('p_'+ps if ps!='ok' else 'r_'+rs)] += 1
                a['excluded_parent'] += pc or 0
                a['excluded_child'] += rc or 0
                a['excluded_unknown'] += int(pc is None)+int(rc is None)
        require(V and W,'empty pool',key)
        a.update(V=len(V),W=len(W),V_correct=sum(x==g for x,c in V.values()),
                 P_correct=sum(V[i][0]==g for i in W),R_correct=sum(y==g for y,c in W.values()),
                 agree=sum(V[i][0]==W[i][0] for i in W),dg=sum(V[i][0]==W[i][0]==g for i in W))
        cols = ('slots missing_arrays arity0 arity1 arity2 arity3 conserved metadata_missing '
                'V W V_correct P_correct R_correct agree dg excluded_parent excluded_child excluded_unknown').split()
        for side in 'pr':
            cols.extend(side+'_'+s for s in ('fractional','nonstring','unknown_cost','nonpositive'))
            cols.extend('drop_'+side+'_'+s for s in REASONS)
        result[key] = (g,V,W,{k:a[k] for k in cols},reasons)
    return result


def draws(V,seed):
    rng = Random(seed)
    keys = sorted(V)
    for _ in range(100000):
        yield keys[rng.randrange(len(keys))]


def consume(V,W,source,budget=250000):
    lanes = {m:dict(paid=[],cost=0,stop=None) for m in 'MIG'}
    stream = []
    for pos,i in enumerate(source,1):
        stream.append(i)
        for m,d in lanes.items():
            if d['stop'] or (m!='M' and i not in W):
                continue
            fee = V[i][1]+(W[i][1] if m=='G' else 0)
            if d['cost']+fee<=budget:
                d['paid'].append(i)
                d['cost'] += fee
            else:
                d['stop'] = [pos,i,fee]
        if all(d['stop'] for d in lanes.values()):
            return stream,lanes
    raise RuntimeError('trial incomplete')


def ballots(V,W,lanes):
    scores = {m:dict(Counter(V[i][0] for i in lanes[path]['paid']))
              for m,path in [('M','M'),('I','I'),('P','G')]}
    paid = lanes['G']['paid']
    pairs = [(V[i][0],W[i][0]) for i in paid]
    child = Counter(y for x,y in pairs)
    d = Counter(x for x,y in pairs if x==y)
    scores['L'] = dict(Counter(x for pair in pairs for x in pair))
    scores.update(C={},T={},E={})
    for x,c in scores['L'].items():
        product = scores['P'].get(x,0)*child[x]
        scores['C'][x] = c+6*d[x]
        scores['T'][x] = [c,product]
        scores['E'][x] = len(pairs)*c+6*product
    top = {}
    for m,s in scores.items():
        best = max(s.values(),default=None)
        top[m] = [x for x in s if s[x]==best]
    return scores,top,d


def score(V,W,g,seed):
    flow,paths = consume(V,W,draws(V,seed))
    scores,top,d = ballots(V,W,paths)
    n = len(paths['G']['paid'])
    require(paths['G']['paid']==paths['I']['paid'][:n],'prefix',seed)
    if V.keys()==W.keys():
        require(paths['M']==paths['I'] and list(scores['M'].items())==list(scores['I'].items()),
                'identical pools',seed)
    require(set(top['T'])<=set(top['L']) and (len(top['L'])!=1 or top['T']==top['L']),'T')
    z = {}
    for m,t in paths.items():
        paid = t['paid']
        a = sum(V[i][1] for i in paid)
        b = sum(W[i][1] for i in paid) if m=='G' else 0
        require(a+b==t['cost']<=250000<a+b+t['stop'][2],'cost',seed,m)
        for k,v in zip(('n','unique','parent','child','remain','empty'),
                       (len(paid),len(set(paid)),a,b,250000-a-b,int(not paid))):
            z[m+'_'+k] = v
    for m,s in scores.items():
        z[m+'_top'] = len(top[m])
        z[m+'_in'] = int(g in top[m])
        z[m+'_F'] = int(top[m][:1]==[g])
        if m in 'MIPL':
            z[m+'_distinct'] = len(s)
            z[m+'_O'] = int(g in s)
            z[m+'_cg'] = s.get(g,0)
            others = [v for x,v in s.items() if x!=g]
            z[m+'_wrong'] = max(others,default='NA')
            z[m+'_wtie'] = others.count(z[m+'_wrong'])
        else:
            rivals = [v for x,v in s.items() if x!=g]
            active = rivals and g in s
            if m=='T':
                z['T_gap'] = s[g][0]-max(rivals)[0] if active else 'NA'
                z['T_product_gap'] = s[g][1]-max(rivals)[1] if active else 'NA'
            else:
                z[m+'_gap'] = s[g]-max(rivals) if active else 'NA'
    for a,b in ('MI','IP','PL','IL','ML','LC','LT','LE','TE','EC','IC','MC'):
        z[a+b+'_flip'] = int(top[a][:1]!=top[b][:1])
        z[a+b+'_set'] = int(set(top[a])!=set(top[b]))
    z.update(L_tie=int(len(top['L'])>1),agree=sum(d.values()),dg=d[g])
    return dict(seed=seed,stream=flow,paths=paths,scores=scores,tops=top,row=z)
