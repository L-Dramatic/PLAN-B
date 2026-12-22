"""第一阶段，先核对独立长度统计和 002 的全部原始票表与截止。"""
import csv
from collections import Counter
import json
from store import B,P,D,check,read,raw_members,guard,save,seal,table,now
from original import rebuild
from methods import deterministic


def main():
    cfg = guard()
    start = now()
    init,x3 = raw_members()
    mapping = read(B/'mapping.json')
    ids = dict(mapping)
    old = read(B/'slots.json')
    check(len(ids)==len(mapping)==len(set(ids.values()))==30 and set(ids)==set(old),'keys')
    raw = {}
    for source in [init,x3]:
        rows = {}
        for line in source.splitlines():
            r = json.loads(line)
            k = r['problem_num']
            check(k not in rows,'duplicate key')
            rows[k] = r
        check(rows.keys()==set(ids.values()),'coverage')
        raw[len(raw)] = rows
    hist = {}
    excluded = []
    slot_count = valid = 0
    for q,k in ids.items():
        a0 = raw[0][k]
        r0 = raw[1][k]
        check(a0['gold_answer']==r0['gold_answer']==old[q]['gold'] and
              type(a0['gold_answer'])==type(r0['gold_answer'])==str,'gold',q)
        seq = r0['all_answers']
        check(len(seq)==len(a0['all_answers'])==len(r0['regen_answers'])==len(old[q]['slots']),
              'arity',q)
        delta,segments = Counter(),Counter()
        for j,a in enumerate(seq):
            slot_count += 1
            check(a[:2]==a0['all_answers'][j][:2],'parent mismatch',q,j)
            r = r0['regen_answers'][j][0]
            check(len(r)>=7 and all(type(x) is int and x>=0 for x in r[4:7]) and r[4]==r[5]+r[6],
                  'conservation',q,j)
            delta[r[4]-a[1]] += 1
            if len(a)>3 and isinstance(a[2],(float,int)) and isinstance(a[3],(float,int)):
                segments[r[4]-a[2]-a[3]] += 1
            saved = old[q]['slots'][j]
            check(saved['slot']==j and saved['parent']==a[:2] and saved['first']==r[:2]
                  and saved['parent_length_meta']==r[4],'original slot',q,j)
            if str(j) in old[q]['pool']:
                valid += 1
            else:
                excluded.append([q,j,saved['parent_status'],saved['first_status']])
        hist[q] = delta,segments
    other,second = rebuild()
    check(hist==second,'dual length',hist,second)
    check((slot_count,valid)==(3840,3838),'slot totals')
    for q,(g,groups,bad) in other.items():
        check({str(i):list(x) for i,x in groups.items()}==old[q]['pool'],'pool mismatch',q)
        check(len(groups)+len(bad)==len(old[q]['slots']),'pool partition')
    hist['ALL'] = tuple(sum((h[j] for h in hist.values()),Counter()) for j in (0,1))
    d = hist['ALL'][0]
    stats = [d[0],sum(v for k,v in d.items() if k<0),sum(v for k,v in d.items() if k>0),
             d[2],min(d),max(d),sum(k*v for k,v in d.items())]
    check(stats==cfg['length_check'],'historical metadata',stats)
    meta = []
    for q,(one,two) in sorted(hist.items()):
        n = sum(one.values())
        for name,h in [('generated',one),('segments',two)]:
            for key in sorted(h) or ['NA']:
                meta.append(dict(qid=q,baseline=name,delta=key,count=h[key],slots=n,
                                 missing=n-sum(h.values()),conserved=n,nonnegative=n,
                                 delta_sum=sum(x*y for x,y in h.items()),
                                 equal=h[0],smaller=sum(v for k,v in h.items() if k<0),
                                 larger=sum(v for k,v in h.items() if k>0),
                                 minimum=min(h,default='NA'),maximum=max(h,default='NA')))
    table(P/'metadata.csv',meta)
    save(P/'excluded.json',excluded)
    save(P/'length_check.json',dict(start=start,end=now(),stats=stats,passed=True,
                                    slots=slot_count,usable=valid,missing=slot_count-sum(hist['ALL'][1].values())))
    with (D/'repeat.csv').open() as f:
        reference = {(r['qid'],int(r['trial'])):r for r in csv.DictReader(f)}
    seen,totals = set(),Counter()
    with (B/'trace.jsonl').open(encoding='utf8') as f:
        for line in f:
            t = json.loads(line)
            row,paid = t['row'],t['paid']
            q = row['qid']
            key = q,row['trial']
            check(key not in seen and {k:str(v) for k,v in row.items()}==reference[key],
                  'historical row',key)
            seen.add(key)
            g,pool,_ = other[q]
            check(all(type(i)==int and i in pool for i in paid),'paid slots',key)
            units = [pool[i] for i in paid]
            a,b = [sum(e[i] for e in units) for i in [2,3]]
            check((len(paid),len(set(paid)),a,b,a+b)==tuple(row[k] for k in
                  ['groups','unique_slots','parent_cost','regen_cost','cost']) and a+b<=250000,
                  'paid units',key)
            stop = t['overflow']
            if stop is None:
                check(len(paid)==t['n'],'no cutoff',key)
            else:
                idx,fee = stop
                check(idx in pool and fee==sum(pool[idx][2:]) and a+b+fee>250000 and
                      len(paid)<t['n'],'first overflow',key)
                totals['overflow'] += 1
            labels,p,r,dd,scores,tops = deterministic([e[:2] for e in units])
            check(labels==t['first_seen'] and len(labels)==row['distinct'] and
                  sum(dd.values())==row['agree'],'first order',key)
            for m,scale in [('L',2),('C',8)]:
                win = tops[m][0] if tops[m] else None
                check(list(scores[m].items())==[(x,v*scale) for x,v in t['tables'][m].items()]
                      and win==t['winners'][m] and int(win==g)==row[m+'_ok']
                      and len(tops[m])==row[m+'_top'] and int(len(tops[m])>1)==row[m+'_tie'],
                      'old ballots',key,m)
                totals[m] += int(win==g)
            totals.update(groups=len(paid),cost=a+b)
    check(seen=={(q,j) for q in ids for j in range(1,501)},'coverage')
    check([totals[k] for k in ('groups','cost','L','C')]==[554289,3605600544,13307,13317],
          'historical sums',dict(totals))
    save(P/'aligned.json',dict(trials=len(seen),totals=totals,passed=True,completed=now()))
    seal('audit',[P/f for f in ('tests.json','metadata.csv','excluded.json','length_check.json','aligned.json')])
    print(stats,dict(totals))


if __name__=='__main__':
    main()
