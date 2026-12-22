"""Second implementation from ZIP and 004 ind- streams."""
from bisect import bisect_right
from itertools import accumulate
from fractions import Fraction as Q
import json, random, zipfile, stat, hashlib, math
from pathlib import Path
from store import check,Z


def valid(item):
    return (isinstance(item,list) and len(item)>=2 and type(item[0]) in [int,str,float]
            and item[0]!='PARSE_FAILED' and type(item[1]) in [float,int] and
            math.isfinite(item[1]) and int(item[1])>0)


def inputs(refs):
    result = {}
    with zipfile.ZipFile(Z) as z:
        items = z.infolist()
        check(len(items)==len({t.filename.casefold() for t in items})==131 and
              sum(t.file_size for t in items)==472354608 and all(not t.flag_bits
              and not stat.S_ISLNK(t.external_attr>>16) and not Path(t.filename).is_absolute()
              and not any(x in t.filename for x in ['..',':',chr(92)]) for t in items),'ZIP safety')
        for model,files in refs.items():
            raw = []
            for ref in files:
                item = z.getinfo(ref['name'])
                check(item.file_size==ref['bytes'] and item.CRC==ref['crc32'],'ZIP size and crc')
                data = z.read(item)
                check(hashlib.sha256(data).hexdigest()==ref['sha256'],'ZIP digest')
                records = {}
                for line in data.splitlines():
                    obj = json.loads(line)
                    k = obj['problem_num']
                    check(type(k)==int and k not in records,'question key')
                    records[k] = obj
                raw.append(records)
            orig,other = raw
            check(len(orig)==30 and orig.keys()==other.keys(),'ZIP questions')
            result[model] = {}
            for key in sorted(orig):
                x,y = orig[key],other[key]
                g = x['gold_answer']
                check(type(g)==str and y['gold_answer']==g,'ZIP gold')
                V,W = {},{}
                for i,(a,b,sub) in enumerate(zip(x['all_answers'],y['all_answers'],y['regen_answers'],strict=True)):
                    check(a[:2]==b[:2] and len(sub)==(1 if model=='M14' else 3),'parent alignment')
                    r = sub[0]
                    check(len(r)>=7 and all(type(v)==int and v>=0 for v in r[4:7])
                          and r[4]-r[5]==r[6],'conservation')
                    if valid(a):
                        V[i] = [str(a[0]),int(a[1])]
                        if valid(r):
                            W[i] = [str(r[0]),int(r[1])]
                result[model][key] = g,V,W,len(x['all_answers'])
    return result


def permute(data,children,seed):
    unseen = set(children)
    first = []
    for k in data:
        if k in unseen:
            first.append(k)
            unseen.remove(k)
    last = sorted(unseen)
    random.Random(seed).shuffle(last)
    return first+last


def close(data,v,w,cap):
    eligible = [(j,i) for j,i in enumerate(data,start=1) if i in w]
    lanes = {}
    for lane in ('G','I'):
        fees = [v[k][1]+int(lane=='G')*w[k][1] for j,k in eligible]
        totals = list(accumulate(fees,initial=0))
        n = bisect_right(totals,cap)-1
        stop = [*eligible[n],fees[n]] if n<len(fees) else None
        lanes[lane] = dict(paid=[i for _,i in eligible[:n]],stop=stop,cost=totals[n])
    return lanes


def bounds(groups,left,joint):
    good = joint['cg']-left['cg']
    if good==0:
        return Q(),Q()
    wrong = groups-good
    num = joint['distinct']-joint['O']
    extra = num-(left['distinct']-left['O'])
    peak = lambda x:0 if x['wrong']=='NA' else x['wrong']
    cap = min(wrong+min(0,1-extra),peak(joint))
    if good>cap:
        lower = Q(1)
    elif good<cap:
        lower = Q(0)
    else:
        lower = 1/Q(min(num,wrong//good)+1)
    diff = peak(joint)-peak(left)
    if good<diff or num*good<wrong:
        upper = Q()
    else:
        required = max(wrong+num-num*good,0)
        if good==diff:
            required = max(required,joint['wtie'])
        upper = Q(1,required+1)
    return lower,upper


def recount(initial,p,r,g):
    seq = {'P':p,'R':r,'L':[v for xy in zip(p,r,strict=True) for v in xy],'I':initial}
    scores = {k:{v:z.count(v) for v in dict.fromkeys(z)} for k,z in seq.items()}
    check(all(scores['L'][v]==p.count(v)+r.count(v) for v in scores['L']),'secondary votes')
    top = {k:[v for v in tab if tab[v]==max(tab.values())] for k,tab in scores.items()}
    features = {}
    errors = {}
    for m,tab in scores.items():
        ranked = sorted([v for v in tab if v!=g],key=tab.get,reverse=True)
        errors[m] = [v for v in ranked if tab[v]==tab[ranked[0]]]
        features[m] = dict(nvotes=len(seq[m]),cg=seq[m].count(g),O=int(g in seq[m]),
                           wrong=tab[ranked[0]] if ranked else 'NA',distinct=len(set(seq[m])),
                           wtie=len(errors[m]))
    low,high = bounds(len(r),features['P'],features['L'])
    same = [x for x,y in zip(p,r) if y==x]
    row = dict(agree=len(same),dg=same.count(g),L_tie=int(len(top['L'])>=2),
               lo=str(low),hi=str(high),overlap=int(any(x in errors['L'] for x in errors['R']))
               if errors['R'] and errors['L'] else 'NA')
    for m,x in features.items():
        t = top[m]
        x.update(top=len(t),F=int(next(iter(t),None)==g),U=str(Q(1,len(t)) if g in t else 0))
        x['in'] = int(g in t)
        for name,v in x.items():
            row[m+'_'+name] = v
    for pair in 'IL IR IP PL PR RL'.split():
        a,b = [top[m] for m in pair]
        row[pair+'_flip'] = int(next(iter(a),None)!=next(iter(b),None))
        row[pair+'_set'] = int(sorted(a)!=sorted(b))
    check(low<=Q(row['R_U'])<=high,'secondary bound',row)
    return scores,top,row


def recompute(data,v,w,g,cap=250000):
    paths = close(data,v,w,cap)
    parents = lambda lane:[v[k][0] for k in paths[lane]['paid']]
    scores,top,row = recount(parents('I'),parents('G'),[w[k][0] for k in paths['G']['paid']],g)
    for m,d in paths.items():
        ids = d['paid']
        child = sum(w[k][1] for k in ids) if m=='G' else 0
        empty = int(len(ids)==0)
        status = 'exhausted' if d['stop'] is None else 'budget'
        info = dict(n=len(ids),unique=len(dict.fromkeys(ids)),cost=d['cost'],parent=d['cost']-child,
                    child=child,empty=empty,remain=cap-d['cost'],stop=status,
                    exact_exhausted=int(d['cost']==cap and status=='exhausted'))
        for k,x in info.items():
            row[m+'_'+k] = x
    return dict(paths=paths,scores=scores,tops=top,row=row)


def replay(record,v,w,g,m,j,t):
    old = (4000+100*m+j)*10000+t
    check(record['seed']==old,'independent seed')
    stream = record['stream']
    order = permute(stream,w,50000000+1000000*m+10000*j+t)
    wr = recompute(stream,v,w,g)
    nr = recompute(order,v,w,g)
    for k in 'IG':
        check(wr['paths'][k]==record['paths'][k],'secondary original cutoff')
    for m in 'IPL':
        check(list(record['scores'][m].items())==list(wr['scores'][m].items())
              and record['tops'][m]==wr['tops'][m],'secondary archived ballots')
    return dict(stream=stream,order=order,WR=wr,NR=nr)
