"""Read historical formats. No sampler or model entry points."""
import gzip
from store import *


def public_pool(k):
    with open(f'reports/{k}/pool.csv') as f:
        rows = list(csv.DictReader(f))
    pairs = {(x['model'],x['qid']):x for x in rows}
    check(len(pairs)==len(rows)==60,'pool count')
    return pairs


def raw(ds):
    if ds=='AIME':
        mapping = {q:str(i) for q,i in read(Path('.private/002/mapping.json'))}
        data = read(Path('.private/004/admission.json'))
    else:
        mapping = {q:i for i,q in read(Path('.private/006/mapping.json')).items()}
        data = read(Path('.private/006/admission.json'))
    check(len(mapping)==len(set(mapping.values()))==30 and
          all(set(mapping.values())==set(data[m]) for m in MODELS),'identity')
    return mapping,data


def inputs(ds):
    k = '005' if ds=='AIME' else '006'
    mapping,data = raw(ds)
    pools = read(Path('.private')/k/'pool.json')
    pub = public_pool(k)
    if k=='005':
        old = public_pool('004')
    origins = {}
    for m in MODELS:
        for q,i in mapping.items():
            g,x,y,*extra = data[m][i]
            v,w = [{int(a):b for a,b in t.items()} for t in (x,y)]
            check(g==data['M14'][i][0] and w and w.keys()<=v.keys(),'admission',m,q)
            check(all(isinstance(s,str) and type(c)==int and c>0 for z in (v,w) for s,c in z.values()),'cost')
            a = sum(v[j][1] for j in w)
            h = a+sum(c for _,c in w.values())
            info = dict(V=len(v),W=len(w),A=a,H=h,Qstar=int(a>250000),
                        I_exhaust=int(a<=250000),G_exhaust=int(h<=250000))
            p = pools[m][q]
            check(all(p[n]==z for n,z in info.items()) and all(pub[m,q][n]==str(z) for n,z in p.items()),'pool')
            if k=='005':
                check(all(old[m,q][n]==str(z) for n,z in extra[0].items()),'004 pool')
            else:
                check(all(p[n]==z for n,z in extra[1].items()),'006 pool')
            origins[m,q] = (v,w,g)
    return sorted(mapping),origins


def trials(ds,m,q):
    with gzip.open(packed(ds,m,q),'rb') as f:
        for t in range(1,2001):
            yield t,json.loads(next(f))
        check(not f.readline(),'trial count',ds,m,q)


def slices(qs):
    for j in range(1,4):
        yield j,qs[10*j-10:10*j]


def lookup(ds,m,j,qs):
    ref = {}
    for reg in REG:
        for b in range(1,5):
            tag = f'{m}-{reg}-b{b}-p{j}'
            names = ['005/'+tag] if ds=='AIME' else ['006/'+tag,'007/'+tag+'-a','007/'+tag+'-b']
            if ds=='AIME' and reg=='WR':
                names.append(f'004/{m}-b{b}-p{j}')
            for name in names:
                k,stem = name.split('/')
                sub = (qs[:5] if stem.endswith('-a') else qs[5:]) if k=='007' else qs
                with open(f'reports/{k}/repeat/{stem}.csv') as f:
                    rows = csv.DictReader(f)
                    for q in sub:
                        for t in range(500*b-499,500*b+1):
                            d = next(rows)
                            for field,value in key(ds,m,q,t,reg).items():
                                if field in d:
                                    check(d[field]==str(value),'old key',name,q,t,field)
                            ref.setdefault((reg,q,t),{})[k] = d
                    check(next(rows,None) is None,'old count')
    return ref


def csvrows(path):
    with path.open(encoding='utf8',newline='') as f:
        yield from csv.DictReader(f)


def shards(directory,ds,m,reg,j,qs):
    result = {}
    for b in range(1,5):
        records = csvrows(OUT/directory/filename(ds,m,reg,b,j))
        for q in qs:
            for t in range(500*b-499,500*b+1):
                row = next(records)
                check(all(str(v)==row[k] for k,v in key(ds,m,q,t,reg).items()),'shard key')
                result[q,t] = row
        check(next(records,None) is None,'shard count')
    return result
