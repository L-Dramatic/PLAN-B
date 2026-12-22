"""Bind selected member bytes first. Access only required fields of selected records."""
from store import P,Z,check,guard,save,seal,read,MAP,MODELS
from pathlib import PurePosixPath
import hashlib,zipfile,stat,zlib,json,math,secrets
from collections import Counter


def select():
    refs = {}
    with zipfile.ZipFile(Z) as z:
        names = set()
        for f in z.infolist():
            n = f.filename
            check(n==f.orig_filename and n.casefold() not in names and not f.flag_bits
                  and not stat.S_ISLNK(f.external_attr>>16) and not n.startswith('/')
                  and not any(c in n for c in (':',chr(92),'..')) and 0<=f.file_size<=74934915,'zip entry')
            names.add(n.casefold())
        check(len(names)==131 and sum(x.file_size for x in z.infolist())==472354608,'zip structure')
        for m,folder in zip(MODELS,['Ministral-3-14B-Reasoning-2512','gpt-oss-20b']):
            prefix = 'data-self-judge/'+folder+'_brumo_jsonl'
            files = [x for x in z.infolist() if str(PurePosixPath(x.filename).parent)==prefix]
            refs[m] = []
            for options in [['_init_semantic','_init'],['_rm25pct_full_x'+i for i in '123']]:
                found = next((ls for s in options if (ls:=[x for x in files if x.filename.endswith(s+'.jsonl')])),[])
                check(len(found)==1,'member selection',m)
                f = found[0]
                refs[m].append(dict(name=f.filename,bytes=f.file_size,crc32=f.CRC))
    return refs


def bind():
    cfg = guard('tests')
    refs = select()
    check(refs==cfg['selection'],'selection')
    with zipfile.ZipFile(Z) as z:
        for files in refs.values():
            for ref in files:
                x = z.read(ref['name'])
                check(zlib.crc32(x)==ref['crc32'] and len(x)==ref['bytes'],'CRC')
                ref['sha256'] = hashlib.sha256(x).hexdigest()
    save(P/'members.json',refs)
    seal('members',[P/'members.json'])


def fields(x):
    a,c = (x+[None,None])[:2] if isinstance(x,list) else (None,None)
    good = type(c) in (int,float) and math.isfinite(c) and int(c)>0
    reason = ('missing' if a is None else 'type' if type(a) not in (str,int,float)
              else 'parse' if a=='PARSE_FAILED' else 'cost' if not good else 'ok')
    return a,c,int(c) if good else 0,reason


def parse(x,y,n,k):
    g = x['gold_answer']
    check(type(g) in (str,int,float) and g!='PARSE_FAILED' and str(g)==str(y['gold_answer'])
          and type(y['gold_answer']) in (str,int,float),'gold')
    check(len(x['all_answers'])==n,'slots')
    v,w,issues = {},{},[]
    d = Counter(dict.fromkeys(['meta_missing','excluded_parent','excluded_child']+
        [s+'_'+h for s in 'PR' for h in ['missing','parse','type','cost','numeric','floatfee','fractional','badfee']],0))
    for i,(u,b,rs) in enumerate(zip(x['all_answers'],y['all_answers'],y['regen_answers'],strict=True)):
        a,c,f,t = fields(u)
        other = fields(b)
        check(str(a)==str(other[0]) and (a is None)==(other[0] is None) and c==other[1] and
              (f,t)==other[2:] and len(rs)==k,'parent or multiplicity',i)
        r = rs[0]
        z,e,h,s = fields(r)
        for lane,ans,cost,fee,reason in [('P',a,c,f,t),('R',z,e,h,s)]:
            if reason!='ok':
                d[lane+'_'+reason] += 1
            d[lane+'_badfee'] += int(not fee)
            d[lane+'_numeric'] += int(type(ans) in (int,float))
            d[lane+'_floatfee'] += int(type(cost)==float)
            d[lane+'_fractional'] += int(type(cost)==float and not cost.is_integer())
        if not isinstance(r,list) or len(r)<7 or None in r[4:7]:
            d['meta_missing'] += 1
        else:
            check(all(type(vv)==int and vv>=0 for vv in r[4:7]) and r[4]==r[5]+r[6],'length',i)
        if t=='ok':
            v[i] = [str(a),f]
            if s=='ok':
                w[i] = [str(z),h]
        if i not in w:
            d['excluded_parent'] += f
            d['excluded_child'] += h
            issues.append([i,t,s,f,h])
    check(v and w,'empty pool')
    A = sum(v[i][1] for i in w)
    H = A+sum(x[1] for x in w.values())
    return str(g),v,w,issues,dict(slots=n,V=len(v),W=len(w),A=A,H=H,Qstar=int(A>250000),
        I_exhaust=int(A<=250000),G_exhaust=int(H<=250000),**d)


def namespace(keys,old):
    ids = {k:secrets.token_hex(8) for k in sorted(keys)}
    check(len(set(ids.values()))==len(ids) and not set(ids.values()).intersection(old),'collision')
    return ids


def prepare():
    guard('tests','members')
    data = {}
    with zipfile.ZipFile(Z) as z:
        for m,files in read(P/'members.json').items():
            both = []
            for ref in files:
                records = {}
                buf = z.read(ref['name'])
                check(hashlib.sha256(buf).hexdigest()==ref['sha256'],'member bytes')
                for line in buf.splitlines():
                    obj = json.loads(line)
                    i = obj['problem_num']
                    check(type(i)==int and i not in records,'input key')
                    records[i] = obj
                both.append(records)
            x,y = both
            check(len(x)==30 and x.keys()==y.keys(),'input keys')
            data[m] = {i:parse(x[i],y[i],64 if m=='M14' else 128,int(files[1]['name'][-7])) for i in x}
    check(data['M14'].keys()==data['G20'].keys(),'cross model keys')
    ids = namespace(data['M14'],dict(read(MAP)))
    save(P/'admission.json',data)
    save(P/'mapping.json',ids)
    seal('fees',[P/'admission.json',P/'mapping.json',P/'members.lock.json'])
    pools = {}
    for m in MODELS:
        pools[m] = {}
        for i,(g,v,w,issues,d) in data[m].items():
            p,r = [[side[k][0] for k in w] for side in (v,w)]
            pools[m][ids[i]] = dict(**d,P_correct=p.count(g),R_correct=r.count(g),
                P_errors=len(set(p)-{g}),R_errors=len(set(r)-{g}),agree=sum(a==b for a,b in zip(p,r)),
                dg=sum(a==b==g for a,b in zip(p,r)))
    save(P/'pool.json',pools)
    seal('pool',[P/'pool.json',P/'fees.lock.json'])


if __name__=='__main__':
    prepare()
