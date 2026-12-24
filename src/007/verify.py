"""Reopen the same 006 trajectories independently. Never redraw or change any stop."""
import gzip,json,csv
from store import P,D,B,guard,seal,read,save,now,check
from alternate import evaluate
from derivative import marked,coefficients
from independent import independent_stats,verdict


def main():
    cfg = guard('tests','main')
    start = now()
    with (D/'pool.csv').open() as f:
        public = {(row['model'],row['qid']):row for row in csv.DictReader(f)}
    admission,mapping,pool = [read(B/(k+'.json')) for k in ('admission','mapping','pool')]
    first = read(P/'main.json')
    stats,decisions = {},{}
    metrics = 'C-Z C-E Z-E E-L Z-L C-L C-I Z-I'.split()
    for model in ('M14','G20'):
        stats[model] = {}
        subset = set()
        check(admission[model].keys()==mapping.keys() and len(mapping)==30,'mapping')
        for ix,(key,q) in enumerate(sorted(mapping.items(),key=lambda t:t[1]),1):
            g,parents,children,issues,features = admission[model][key]
            v = {int(i):pair for i,pair in parents.items()}
            w = {int(i):pair for i,pair in children.items()}
            ref = public[model,q]
            check(all(str(value)==ref[k] for k,value in pool[model][q].items()) and
                  all(str(value)==ref[k] for k,value in features.items()),'pool')
            a = sum(v[k][1] for k in w)
            h = a+sum(c for label,c in w.values())
            check([len(v),len(w),a,h,int(a>250000)]==[int(ref[k]) for k in 'V W A H Qstar'.split()],'charge pool')
            if a>250000:
                subset.add(q)
            pairs = []
            count = 0
            name = f'{model}-{q}.gz'
            with gzip.open(B/('new1'+name),'rb') as src,gzip.open(P/name,'rb') as control:
                for t,line in enumerate(src,1):
                    x = json.loads(line)
                    z = {}
                    try:
                        for reg in ('NR','WR'):
                            z[reg] = evaluate(x[reg],x['order' if reg=='NR' else 'stream'],v,w,reg=='NR',g)
                            count += len(z[reg]['N'])
                        expected = json.loads(next(control))
                        check(z==expected,'candidate evidence',model,q,t,z,expected)
                    except Exception:
                        save(P/'second_case.json',[model,q,t,x,z])
                        raise
                    pairs.append((z['WR']['row'],z['NR']['row']))
                check(len(pairs)==2000 and not control.readline(),'coverage')
            calc = independent_stats(pairs,'CZELI',metrics)
            calc['candidates'] = count
            check(calc==first['stats'][model][q],'independent moments',model,q,calc)
            stats[model][q] = calc
            marked.cache_clear()
            coefficients.cache_clear()
            if ix%10==0:
                print(model,ix,now(),flush=True)
        decisions[model] = verdict(stats[model],subset,metrics,cfg['history']['drop'])
        check(decisions[model]==first['decisions'][model],'decisions',model,decisions)
    save(P/'second.json',dict(start=start,end=now(),stats=stats,decisions=decisions))
    seal('second',[P/'second.json',P/'main.lock.json'])


if __name__=='__main__':
    main()
