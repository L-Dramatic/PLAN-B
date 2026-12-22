"""Second implementation from ZIP and 005 ind- ballots."""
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
                check(type(g) in (int,str,float) and str(y['gold_answer'])==str(g),'ZIP gold')
                V,W = {},{}
                for i,(a,b,sub) in enumerate(zip(x['all_answers'],y['all_answers'],y['regen_answers'],strict=True)):
                    check(str(a[0])==str(b[0]) and a[1]==b[1] and len(sub)==int(files[1]['name'].split('_x')[-1].split('.')[0]),'parent alignment')
                    r = sub[0]
                    if isinstance(r,list) and len(r)>=7 and all(u is not None for u in r[4:7]):
                        check(all(type(v)==int and v>=0 for v in r[4:7])
                          and r[4]-r[5]==r[6],'conservation')
                    if valid(a):
                        V[i] = [str(a[0]),int(a[1])]
                        if valid(r):
                            W[i] = [str(r[0]),int(r[1])]
                result[model][key] = str(g),V,W,len(x['all_answers'])
    return result


def permute(data,children,seed):
    unseen = set(children)
    first = []
    for k in data:
        if k in unseen:
            first.append(k)
            unseen.remove(k)
    last = sorted(unseen)
    gen = random.Random(seed)
    for end in range(len(last),1,-1):
        other = gen.randrange(end)
        last[other],last[end-1] = last[end-1],last[other]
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


def interval(d):
    n = d['R_top']
    if d['R_in']==0:
        return Q(),Q()
    if n==1 or d['L_U']=='1':
        return Q(1),Q(1)
    common = str(d['overlap'])=='1'
    absent = d['P_cg']==0
    if d['L_in']==0:
        return Q(),Q(int(not common),n if absent else 1)
    if absent or not common:
        value = Q(1,n if absent else 1)
        return value,value
    return max(Q(1,d[k+'_wtie']+1) for k in 'RL'),Q(1,2)


def table(i,p,r):
    seq = dict(I=i,P=p,R=r,L=[v for xy in zip(p,r,strict=True) for v in xy])
    s = {k:{v:z.count(v) for v in dict.fromkeys(z)} for k,z in seq.items()}
    match = [a for a,b in zip(p,r) if a==b]
    s['C'] = {x:p.count(x)+r.count(x)+6*match.count(x) for x in s['L']}
    return s


def select(s):
    def winners(d):
        rank = sorted(d,key=d.get,reverse=True)
        return [k for k in rank if d[k]==d[rank[0]]]
    t = {k:winners(v) for k,v in s.items()}
    r,p = s['R'],s['P']
    n = sum(r.values())
    t['X'] = winners({x:(n+1)*r.get(x,0)+p.get(x,0) for x in dict.fromkeys([*r,*p])})
    t['J'] = winners(s['L' if len(t['R'])>1 else 'R'])
    if len(t['R'])==1:
        check(t['X']==t['J']==t['R'],'unique')
    else:
        check(t['J']==t['L'],'switch')
    return t


def grade(s,t,g):
    row = {}
    peaks = {}
    for m in 'IPRL':
        d = s[m]
        errors = sorted((x for x in d if x!=g),key=d.get,reverse=True)
        peaks[m] = [x for x in errors if d[x]==d[errors[0]]]
        info = dict(nvotes=sum(d.values()),cg=d.get(g,0),O=int(d.get(g,0)>0),
                    wrong=d[errors[0]] if errors else 'NA',distinct=len(d),wtie=len(peaks[m]))
        for key,val in info.items():
            row[m+'_'+key] = val
    for m,a in t.items():
        row[m+'_top'] = len(a)
        row[m+'_F'] = int(next(iter(a),None)==g)
        row[m+'_in'] = int(g in a)
        row[m+'_U'] = str(Q(1,len(a)) if g in a else 0)
    row['overlap'] = int(any(k in peaks['R'] for k in peaks['L'])) if peaks['R'] and peaks['L'] else 'NA'
    lo,hi = interval(row)
    check(lo<=Q(row['X_U'])<=hi,'ind bound',row)
    joint = [a for a in t['L'] if a in t['R']]
    check(not joint or sorted(t['X'])==sorted(joint),'ind intersection')
    vals = [s['P'].get(a,0) for a in t['R']]
    high = max(vals,default=0)
    nr,nl = len(vals),len(t['L'])
    layer = min(nr,2)+int(nr>1 and len(s['R'])<sum(s['R'].values()))
    case = 4+int(bool(joint))+int(len(joint)==nl) if nr>1 else (
        3 if not joint else 1+int(nl>1)) if nr else 0
    row.update(X_lo=str(lo),X_hi=str(hi),intersection=len(joint),
        R_max=s['R'][t['R'][0]] if nr else 0,P_peak=high,peak_n=vals.count(high),
        layer=layer,case=case,shrink=int(nr>row['X_top']),
        rescue=int(nr>=2 and row['X_in']>row['L_in']),loss=int(nr>=2 and row['X_in']<row['L_in']),
        L_tie=int(nl>=2))
    for pair in 'XR XL XJ JR JL XI XC LC RC IL IR IP PL PR RL'.split():
        if 'C' in pair and 'C' not in s:
            continue
        a,b = [t[m] for m in pair]
        row[pair+'_flip'] = int(next(iter(a),None)!=next(iter(b),None))
        row[pair+'_set'] = int(sorted(a)!=sorted(b))
    return row


def recompute(data,v,w,g,cap=250000):
    paths = close(data,v,w,cap)
    parents = lambda lane:[v[k][0] for k in paths[lane]['paid']]
    p = parents('G')
    r = [w[k][0] for k in paths['G']['paid']]
    scores = table(parents('I'),p,r)
    top = select(scores)
    row = grade(scores,top,g)
    same = [a for a,b in zip(p,r) if a==b]
    row.update(agree=len(same),dg=same.count(g))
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


def replay(v,w,g,m,j,t):
    seed = (6000+100*m+j)*10000+t
    gen = random.Random(seed)
    keys = tuple(sorted(v))
    stream = []
    left = [250000,250000]
    while max(left)>=0:
        check(len(stream)<100000,'ind cap')
        k = gen.choice(keys)
        stream.append(k)
        if k in w:
            left[0] -= v[k][1]
            left[1] -= v[k][1]+w[k][1]
    order = permute(stream,w,(7000+100*m+j)*10000+t)
    return dict(stream=stream,order=order,WR=recompute(stream,v,w,g),NR=recompute(order,v,w,g))
