"""Independent parsing, restricted subsequences, prefix sums and ranking."""
import json, random
from itertools import accumulate
from math import isfinite
from storage import require


def decode(x):
    if type(x)!=list or len(x)<2:
        return 'missing',None
    value,length = x[:2]
    known = isinstance(length,(float,int)) and not isinstance(length,bool) and isfinite(length)
    reason = ('null' if value is None else 'parse' if value=='PARSE_FAILED' else
              'answer_type' if type(value) not in [str,int,float] else 'bad_cost' if not known else
              'nonpositive' if length<1 else 'ok')
    return reason,length if known else None


def parse(init,regen):
    a,b = [[json.loads(line) for line in data.splitlines()] for data in (init,regen)]
    by = lambda r:r['problem_num']
    result = {}
    for u,v in zip(sorted(a,key=by),sorted(b,key=by),strict=True):
        key = by(u)
        require(type(key)==type(by(v))==int and key==by(v) and key not in result,'secondary key')
        g = v['gold_answer']
        require(g==u['gold_answer'] and type(g)==str,'secondary truth')
        groups = v['regen_answers']
        parents = u['all_answers']
        require(len(groups)<=len(parents),'secondary length')
        V,W = {},{}
        reasons = []
        meta = 0
        lengths = []
        flags = {}
        for side in 'pr':
            for name in ['fractional','nonstring','unknown_cost','nonpositive']:
                flags[side+'_'+name] = 0
        for i,(x,y) in enumerate(zip(parents,v['all_answers'],strict=True)):
            require(x[0:2]==y[0:2],'secondary parent')
            sub = groups[i] if i<len(groups) else []
            require(isinstance(sub,list) and len(sub)<=3,'secondary shape')
            z = next(iter(sub),None)
            if z and len(z)>6 and None not in z[4:7]:
                h,j,k = z[4:7]
                require(all(type(q)==int for q in (h,j,k)) and min(h,j,k)>=0 and h-j==k,
                        'secondary conservation')
                meta += 1
            p,c = decode(y)
            r,d = decode(z)
            reasons.append([p,r])
            lengths.append((c,d))
            for side,row,cost in [('p',y,c),('r',z,d)]:
                flags[side+'_fractional'] += int(cost!=None and cost%1!=0)
                flags[side+'_nonstring'] += int(bool(row) and not isinstance(row[0],str))
                flags[side+'_unknown_cost'] += int(cost is None)
                flags[side+'_nonpositive'] += int(cost is not None and cost<1)
            if p=='ok':
                V[i] = [str(y[0]),int(c)]
                if r=='ok':
                    W[i] = [str(z[0]),int(d)]
        require(len(W)>0,'secondary empty')
        failed = [lengths[i] for i in range(len(parents)) if i not in W]
        left = [V[i][0] for i in W]
        right = [v[0] for v in W.values()]
        matches = [l for l,r in zip(left,right) if l==r]
        info = dict(flags,slots=len(parents),missing_arrays=len(parents)-len(groups),V=len(V),W=len(W),
                    V_correct=[v[0] for v in V.values()].count(g),P_correct=left.count(g),
                    R_correct=right.count(g),agree=len(matches),dg=matches.count(g),
                    conserved=meta,metadata_missing=len(parents)-meta,
                    excluded_parent=sum(x or 0 for x,y in failed),excluded_child=sum(y or 0 for x,y in failed),
                    excluded_unknown=sum(t is None for pair in failed for t in pair))
        for h in range(4):
            info['arity'+str(h)] = sum(len(s)==h for s in groups)+(len(parents)-len(groups) if h==0 else 0)
        for name in ['missing','null','parse','answer_type','bad_cost','nonpositive']:
            info['drop_p_'+name] = sum(p==name for p,r in reasons)
            info['drop_r_'+name] = reasons.count(['ok',name])
        result[key] = g,V,W,info,reasons
    return result


def prefix(V,W,seq,B=250000):
    full,within = [],[]
    cum_v = cum_w = 0
    for pos,i in enumerate(seq,1):
        full.append((pos,i))
        cum_v += V[i][1]
        if i in W:
            within.append((pos,i))
            cum_w += V[i][1]
        # Positive continuation costs imply that I closes last or jointly.
        if cum_w>B and cum_v>B:
            break
    else:
        raise RuntimeError('secondary incomplete')
    output = {}
    for m,series in [('I',within),('M',full),('G',within)]:
        costs = [V[i][1]+(0 if m!='G' else W[i][1]) for _,i in series]
        sums = list(accumulate(costs,initial=0))
        cut = next(k for k,total in enumerate(sums[1:]) if total>B)
        output[m] = dict(paid=[i for p,i in series[:cut]],cost=sums[cut],
                         stop=[*series[cut],costs[cut]])
    return [i for p,i in full],output


def classify(V,W,paths):
    parents = {m:[V[i][0] for i in paths[m]['paid']] for m in 'MIG'}
    a = parents['G']
    b = [W[j][0] for j in paths['G']['paid']]
    both = [v for pair in zip(a,b) for v in pair]
    cubic = {}
    same = []
    for x,y in zip(a,b):
        if x==y:
            same.append(y)
            cubic[x] = cubic.get(x,0)+8
        else:
            for v in (x,y):
                cubic[v] = cubic.get(v,0)+1
    table = {}
    for m,values in [('M',parents['M']),('I',parents['I']),('P',a),('L',both)]:
        table[m] = {v:values.count(v) for v in dict.fromkeys(values)}
    table['C'] = cubic
    imbalance = {x:abs(a.count(x)-b.count(x)) for x in cubic}
    E2 = {x:2*len(a)*c+3*(c*c-imbalance[x]**2) for x,c in table['L'].items()}
    table['E'] = {x:v//2 for x,v in E2.items()}
    table['T'] = {x:[c,(c*c-imbalance[x]**2)//4] for x,c in table['L'].items()}
    rank = {m:sorted(t,key=t.get,reverse=True) for m,t in table.items() if m!='T'}
    winners = {m:[x for x in seq if table[m][x]==table[m][seq[0]]] for m,seq in rank.items()}
    winners['T'] = [v for v in winners['L'] if imbalance[v]==min(imbalance[x] for x in winners['L'])]
    return table,winners,same


def replay(V,W,g,m,j,t):
    seed = 40000000+(m*100+j)*10000+t
    rng = random.Random(seed)
    v = list(sorted(V.keys()))
    seq,paths = prefix(V,W,(v[rng.randrange(0,len(v))] for _ in range(100000)))
    tables,top,same = classify(V,W,paths)
    out = dict(agree=len(same),dg=same.count(g),L_tie=int(len(top['L'])>=2))
    for lane,d in paths.items():
        ix = d['paid']
        child = sum(W[k][1] for k in ix) if lane=='G' else 0
        out.update({lane+'_n':len(ix),lane+'_unique':len(dict.fromkeys(ix)),
                    lane+'_child':child,lane+'_parent':d['cost']-child,
                    lane+'_remain':250000-d['cost'],lane+'_empty':int(len(ix)==0)})
    for name,s in tables.items():
        w = top[name]
        out[name+'_F'] = int(bool(w) and w[0]==g)
        out[name+'_in'] = int(g in w)
        out[name+'_top'] = len(w)
        bad = sorted((score for x,score in s.items() if x!=g),reverse=True)
        if name in 'MIPL':
            out[name+'_distinct'] = len(s)
            out[name+'_O'] = int(s.get(g,0)>0)
            out[name+'_cg'] = s[g] if g in s else 0
            out[name+'_wrong'] = bad[0] if bad else 'NA'
            out[name+'_wtie'] = sum(x==bad[0] for x in bad)
        elif name=='T':
            for h,k in enumerate(['T_gap','T_product_gap']):
                out[k] = s[g][h]-bad[0][h] if g in s and bad else 'NA'
        else:
            out[name+'_gap'] = s[g]-bad[0] if g in s and bad else 'NA'
    for pair in 'MI IP PL IL ML LC LT LE TE EC IC MC'.split():
        x,y = map(top.get,pair)
        first = lambda z:next(iter(z),None)
        out[pair+'_flip'] = int(first(x)!=first(y))
        out[pair+'_set'] = int(sorted(x)!=sorted(y))
    return dict(seed=seed,stream=seq,paths=paths,scores=tables,tops=top,row=out)
