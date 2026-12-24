"""Primary pass, using only the locked 006 BRUMO ballot records and public anchors."""
import gzip,json,csv
from store import guard,P,B,D,MODELS,read,save,seal,now,check
from primary import evaluate
from stats import summarize,judge
from rook import hits,rectangle

PAIRS = 'C-Z C-E Z-E E-L Z-L C-L C-I Z-I'.split()


def baseline(model,part):
    records = {}
    for reg in ('WR','NR'):
        for b in range(1,5):
            with (D/f'repeat/{model}-{reg}-b{b}-p{part}.csv').open() as f:
                for r in csv.DictReader(f):
                    i = r['qid'],int(r['trial']),reg
                    check(i not in records and r['regime']==reg and r['model']==model and
                          r['dataset']=='BRUMO' and int(r['block'])==b==(i[1]-1)//500+1,'public key')
                    records[i] = r
    check(len(records)==40000,'public coverage')
    return records


def main():
    cfg = guard('tests')
    start = now()
    source = read(B/'admission.json')
    ids = {q:i for i,q in read(B/'mapping.json').items()}
    pools = read(B/'pool.json')
    check(len(ids)==30 and set(ids)==set(pools['M14'])==set(pools['G20']),'mapping')
    stats,decisions = {},{}
    paths = [P/'tests.lock.json']
    for model in MODELS:
        stats[model] = {}
        for idx,q in enumerate(sorted(ids)):
            if idx%10==0:
                anchors = baseline(model,idx//10+1)
            gold = source[model][ids[q]][0]
            name = f'{model}-{q}.gz'
            paths.append(P/name)
            rows = []
            num_candidates = 0
            with gzip.open(B/('new1'+name),'rt',encoding='utf8') as src,gzip.open(
                    P/name,'xt',encoding='utf8',compresslevel=1) as dst:
                for t in range(1,2001):
                    trial = json.loads(next(src))
                    record = {}
                    for reg in ('WR','NR'):
                        try:
                            record[reg] = evaluate(trial[reg],anchors[q,t,reg],gold)
                        except Exception:
                            save(P/'main_case.json',[model,q,t,reg,trial[reg]])
                            raise
                        num_candidates += len(record[reg]['labels'])
                    rows.append([z['row'] for z in record.values()])
                    dst.write(json.dumps(record,separators=(',',':'))+'\n')
                check(not src.readline(),'archive count')
            stat = summarize(rows,'CZELI',PAIRS)
            stat['candidates'] = num_candidates
            stats[model][q] = stat
            hits.cache_clear()
            rectangle.cache_clear()
            if idx%10==9:
                print(model,idx+1,now(),flush=True)
        star = [q for q,x in pools[model].items() if x['Qstar']]
        decisions[model] = judge(stats[model],star,PAIRS,cfg['history']['drop'])
    save(P/'main.json',dict(start=start,end=now(),stats=stats,decisions=decisions))
    seal('main',paths+[P/'main.json'])


if __name__=='__main__':
    main()
