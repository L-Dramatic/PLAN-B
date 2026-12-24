"""Only after the action log is locked. Public rows staged privately for verification."""
import gzip
from store import *


def derive(tag,runs,right):
    row = tag.copy()
    s = runs['S0']
    n = s['n']
    for m in MODES:
        r = runs[m]
        for k in ['T','W','n','issued','finished','cancelled','peak','bursts','certified']:
            row[m+'_'+k] = r[k]
        row[m+'_events'] = len(r['events'])-1
        row[m+'_idle'] = 4*r['T']-r['W']
        row[m+'_same_winner'] = int(r['winner']==s['winner'])
        row[m+'_same_stop'] = int(n==r['n'])
        row[m+'_same_work'] = int(r['W']==s['W'])
        row[m+'_correct'] = right
    for x,y in zip(MODES,MODES[1:]):
        edge = x+y
        diff = [a-b for a,b in zip(runs[x]['starts'][:n],runs[y]['starts'][:n],strict=True)]
        row[edge+'_gain'] = runs[x]['T']-runs[y]['T']
        row[edge+'_early'] = sum(v>0 for v in diff)
        row[edge+'_advance'] = sum(diff)
        row[edge+'_late'] = sum(v<0 for v in diff)
    g,q = runs['G'],runs['Q']
    row.update(holes=g['holes'],local=g['local'],extra=q['issued']-n,wasted=q['finished']-n,
               waste_work=sum(q['cost'][i] for i in range(n,q['issued']) if q['ends'][i]<=q['T']),
               cancel_work=sum(q['cost'][j-1] for j in q['cut']),extra_work=q['W']-g['W'],
               same_time_Q=int(q['T']==g['T']),zero_cost_slots=s['cost'].count(0),
               history_error=0,unsafe_issues=0)
    return row


if __name__=='__main__':
    guard('tests','input','schedule')
    gold = read(OLD/'gold.json')
    prior = iter(read(OLD/'states.json'))
    outcomes = iter(read(OLD/'outcome.json'))
    folder = P/'repeat'
    folder.mkdir()
    files = []
    totals = [0]*6
    for f,b,name in chunks():
        dest = folder/(name+'.csv')
        rows = []
        before,after = [records(PUB/k/dest.name) for k in ('pilot','repeat')]
        with gzip.open(P/(name+'.gz'),'rb') as stream:
            for line,x,y in zip(stream,before,after,strict=True):
                tag,runs = json.loads(line)
                a,o = next(prior),next(outcomes)
                check(tag==key(a)==key(o) and key(x)==key(y)=={k:str(v) for k,v in tag.items()},'keys',tag)
                s = runs['S0']
                n,w,t = s['n'],s['winner'],s['W']
                correct = int(w==str(gold[tag['qid']]))
                check([w,n,t]==a['predictions']['ASC'] and s['T']==t,'009 winner',tag)
                for col,val in [('nASC',n),('yASC',correct),('tASC',t)]:
                    check(val==o[col]==int(y[col]),'009 endpoint',tag,col)
                rows.append(derive(tag,runs,correct))
                for j,val in enumerate((1,n,correct,t,n==4,n==32)):
                    totals[j] += val
        check(len(rows)==2000,'shard')
        write(dest,rows)
        files.append(dest)
    check(next(prior,None) is None and next(outcomes,None) is None and
          totals==[40000,413661,30802,3667956927,23143,5594],'historical controls',totals)
    save(P/'matched.json',dict(totals=totals,time=now()))
    seal('scored',files+[P/'matched.json',P/'schedule.lock.json'])
    print('Matched 009',totals,now())
