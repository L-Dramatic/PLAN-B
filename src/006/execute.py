"""Orchestration and exact comparison. No reuse of vote/fee logic between implementations."""
import csv,gzip,json,re
from contextlib import ExitStack
from store import P,B,D,MAP,MODELS,read,save,now,guard,seal,check,Path


def anchors(model,part):
    rows = {}
    for reg in ('WR','NR'):
        for b in range(1,5):
            with (D/f'repeat/{model}-{reg}-b{b}-p{part}.csv').open() as f:
                for r in csv.DictReader(f):
                    k = r['qid'],int(r['trial']),reg
                    check(r['model']==model and r['regime']==reg and int(r['block'])==b==(k[1]-1)//500+1
                          and k not in rows,'anchor key')
                    rows[k] = r
    check(len(rows)==40000,'anchor count')
    return rows


def old_one(record,g,q,t,refs,second):
    if second:
        from alternate import select as choose,grade as score
    else:
        from primary import decide as choose,score
    pair = {}
    for reg in ('WR','NR'):
        obj = record[reg]
        s = obj['scores']
        top = choose(s)
        check(all(top[m]==obj['tops'][m] for m in 'IPRL'),'old sets',q,t)
        r = score(s,top,g)
        ref = refs[q,t,reg]
        for k,v in r.items():
            if k in ref:
                check(str(v)==ref[k],'005 alignment',q,t,k)
        pair[reg] = dict(scores=s,tops=top,row=r)
    return pair


def run(archive,second):
    stage = ('old' if archive else 'new')+('2' if second else '1')
    previous = dict(old1='members',old2='old1',new1='pool',new2='new1')[stage]
    cfg = guard('tests',previous,*(() if archive else ('members','fees','pool')))
    files = [P/(previous+'.lock.json')]
    if second:
        import alternate
        from independent import independent_stats as summarize,verdict as judge
        locked = read(P/(previous+'.json'))
    else:
        import primary
        from stats import summarize,judge
    if archive:
        source = read(Path('.private/004/admission.json'))
        mapping = read(MAP)
        ids = dict(mapping)
        check(len(mapping)==len(ids)==len(set(ids.values()))==30 and
              all(type(i)==int and re.fullmatch('[0-9a-f]{16}',q) for q,i in mapping),'005 identity')
        methods,pairs = 'IRLJX','X-R X-L X-I J-R J-L J-I J-X L-J L-R'.split()
    else:
        source = read(P/'admission.json')
        ids = {q:int(i) for i,q in read(P/'mapping.json').items()}
        pools = read(P/'pool.json')
        methods,pairs = 'IPRLJXC','X-R J-R J-X L-J L-R X-L X-I X-C L-I R-I C-I'.split()
        if second:
            raw = alternate.inputs(read(P/'members.json'))
    stats,decision = {},{}
    start = now()
    for m,model in enumerate(MODELS):
        check(set(source[model])==set(map(str,ids.values())),'keys')
        star = []
        stats[model] = {}
        for idx,q in enumerate(sorted(ids)):
            i = ids[q]
            saved = source[model][str(i)]
            if archive:
                if idx%10==0:
                    refs = anchors(model,idx//10+1)
                g = saved[0]
            else:
                pool = pools[model][q]
                if second:
                    g,v,w,n = raw[model][i]
                    check(g==saved[0] and v=={int(k):a for k,a in saved[1].items()} and
                          w=={int(k):a for k,a in saved[2].items()},'independent pool',model,q)
                    j = sorted(raw[model]).index(i)
                    a = sum(fee for k,(ans,fee) in v.items() if k in w)
                    h = sum(v[k][1]+fee for k,(ans,fee) in w.items())
                    expected = [n,len(v),len(w),a,h,sum(v[k][0]==g for k in w),sum(z[0]==g for z in w.values()),
                        sum(v[k][0]==z[0] for k,z in w.items()),sum(v[k][0]==g==z[0] for k,z in w.items()),
                        len({v[k][0] for k in w if v[k][0]!=g}),len({z[0] for z in w.values() if z[0]!=g})]
                    check(expected==[pool[k] for k in 'slots V W A H P_correct R_correct agree dg P_errors R_errors'.split()],
                          'pool counts')
                    if a>250000:
                        star.append(q)
                else:
                    j = sorted(ids.values()).index(i)
                    g = saved[0]
                    v,w = [{int(k):a for k,a in side.items()} for side in saved[1:3]]
                    if pool['Qstar']:
                        star.append(q)
            name = f'{model}-{q}.gz'
            rows = []
            with ExitStack() as stack:
                def open_in(p):
                    return stack.enter_context(gzip.open(p,'rt',encoding='utf8'))
                if archive:
                    old = open_in(B/(('ind-' if second else '')+name))
                if second:
                    first = open_in(P/(previous+name))
                else:
                    path = P/(stage+name)
                    files.append(path)
                    output = stack.enter_context(gzip.open(path,'xt',encoding='utf8',compresslevel=1))
                for t in range(1,2001):
                    if archive:
                        item = old_one(json.loads(next(old)),g,q,t,refs,second)
                    elif second:
                        item = alternate.replay(v,w,g,m,j,t)
                    else:
                        item = primary.run_one(v,w,g,60000000+1000000*m+10000*j+t,pool)
                    if second:
                        z = json.loads(next(first))
                        check(z==item and all(list(z[r]['scores'][k])==list(item[r]['scores'][k])
                            for r in ['WR','NR'] for k in z[r]['scores']),'dual mismatch',model,q,t,z,item)
                    else:
                        output.write(json.dumps(item,separators=(',',':'))+'\n')
                    rows.append([item[r]['row'] for r in ('WR','NR')])
                check((not archive or not old.readline()) and (not second or not first.readline()),'lines')
            rec = summarize(rows,methods,pairs)
            stats[model][q] = rec
            if second:
                check(rec==locked['stats'][model][q],'statistics',model,q,rec)
        if not archive:
            decision[model] = judge(stats[model],star,pairs)
            if second:
                check(decision[model]==locked['decision'][model],'judgment',model)
        print(stage,model,60000,now(),flush=True)
    file = P/(stage+'.json')
    save(file,dict(start=start,end=now(),stats=stats,decision=decision))
    seal(stage,files+[file])
