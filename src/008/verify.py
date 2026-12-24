"""Independent trajectory pass, integer scaling within each question."""
from math import lcm
from fractions import Fraction as F
from collections import defaultdict, Counter
from inputs import *
from alternate import decide,evaluate

NAMES = 'I C L T TA TB T0'.split()
PAIRS = 'T-I T-C T-L T-TA T-TB T-T0 C-I L-I'.split()


def contribution(n,chosen,taken,total):
    if not 0<chosen<n:
        return F()
    f = F(chosen,n)
    return 100*f*(1-f)*(F(taken,chosen)-F(total-taken,n-chosen))


def tally(rows):
    scale = lcm(*(u.denominator for _,_,_,scores in rows for u in scores))
    arrays = defaultdict(list)
    cells = defaultdict(list)
    selected = defaultdict(list)
    for s,same,actions,z in rows:
        for name,u in zip(NAMES,z,strict=True):
            arrays[name].append(u.numerator*(scale//u.denominator))
        for k in PAIRS:
            x,y = k.split('-')
            arrays[k].append(arrays[x][-1]-arrays[y][-1])
        d = arrays['C-I'][-1]
        cells[s].append(d)
        if same:
            cells['same_slot'].append(d)
        for name,a in zip(NAMES[3:],actions):
            if a=='C':
                selected[name].append(d)
    def stats(vals):
        return [F(sum(vals),scale),F(sum(u for u in vals if u>0),scale),
                F(sum(u*u for u in vals),scale**2),sum(u>0 for u in vals),sum(u<0 for u in vals)]
    total = {k:stats(x) for k,x in arrays.items()}
    blocks = [{k:stats(x[b:b+500]) for k,x in arrays.items()} for b in range(0,2000,500)]
    states = {s:[len(cells[s])]+stats(cells[s]) for s in ['00','01','10','11','same_slot']}
    counts = {k:len(selected[k]) for k in NAMES[3:]}
    w = {k:contribution(2000,counts[k],sum(selected[k]),sum(arrays['C-I']))/scale for k in NAMES[3:6]}
    return dict(total=total,blocks=blocks,states=states,counts=counts,W=w)


def compare(v,w,g,item,reg,proof,p,y,source,costs):
    nr = reg=='NR'
    s,tabs,tops,values,fees = evaluate(v,w,g,item['order' if nr else 'stream'],item[reg]['paths'],nr)
    chosen = decide(source,s)
    check(p['S']==s==p['A']+p['B'] and chosen==tuple(p[k] for k in NAMES[3:]),'second actions')
    a = chosen[0]
    for k in 'ICL':
        check(list(tabs[k].items())==list(proof['tables'][k].items()),'ordered votes')
    tops['T'] = tops[a]
    check(tops==proof['tops'],'top sets')
    for k in 'ICLT':
        check(tuple(y[k+'_'+x] for x in ['top','in','U','F'])==tuple(map(str,values[a if k=='T' else k])),'score')
    for k in 'ICL':
        x,t = tops[k],tops[a]
        typ = 'same' if x==t else ('both_tied' if len(t)>1 else 'from_tie') if len(x)>1 else (
              'to_tie' if len(t)>1 else 'loss' if g in x else 'rescue' if g in t else 'wrong_switch')
        check(int(y['T'+k+'_set'])==int(sorted(t)!=sorted(x)) and
              int(y['T'+k+'_flip'])==int(t[:1]!=x[:1]) and y['T'+k+'_kind']==typ,'changes')
    for k in 'IGT':
        data = fees[('G' if a=='C' else 'I') if k=='T' else k]
        check(all(str(v)==y[k+'_'+x] for x,v in data.items()),'cost fields')
    for name,act in zip(NAMES,('I','C','L')+chosen):
        fee = fees['I' if act=='I' else 'G']
        for col in ('cost','remain','n'):
            costs[name,col].append(fee[col])
        costs[name,'exhausted'].append(int(fee['stop']=='exhausted'))
        costs[name,'exact'].append(fee['exact_exhausted'])
        costs[name,'C'].append(int(act=='C'))
    u = item[reg]['paths']['G']['paid']
    same = int(u[0]==u[1])
    check(same==int(y['same_slot']) and int(y['Qstar'])==int(sum(v[k][1] for k in w)>250000)
          and int(y['full_pool'])==int(not (v.keys()-w.keys())),'flags')
    return [(s,same,chosen,tuple(values[k][j] for k in ('I','C','L')+chosen)) for j in (2,3)]


def price(arrays):
    results = {}
    for k in NAMES:
        estimates = results[k] = {}
        for field in ('cost','remain','n'):
            v = arrays[k,field]
            h = sorted(Counter(v).items())
            check(len(v)==60000,'budget coverage')
            cum = 0
            for x,n in h:
                if cum<30000<=cum+n:
                    med = x
                if cum<54000<=cum+n:
                    high = x
                cum += n
            estimates[field] = [sum(v),min(v),med,high,max(v),v.count(2)]
        for field in ('exhausted','exact','C'):
            estimates[field] = sum(arrays[k,field])
    return results


if __name__=='__main__':
    guard('tests','source','confirmed','pilots','main')
    source = read(P/'alternate.json')
    files = []
    for ds in DS:
        qs,data = inputs(ds)
        for m in MODELS:
            for r in REG:
                costs = defaultdict(list)
                stats = {}
                for j,subset in slices(qs):
                    pilots = shards('pilot',ds,m,r,j,subset)
                    outcomes = shards('repeat',ds,m,r,j,subset)
                    for q in subset:
                        v,w,g = data[m,q]
                        rows = {'U':[],'F':[]}
                        with gzip.open(P/f'{ds}-{m}-{q}.gz','rb') as proof:
                            for (t,item),rawrow in zip(trials(ds,m,q),proof,strict=True):
                                values = compare(v,w,g,item,r,json.loads(rawrow)[r],pilots[q,t],
                                                 outcomes[q,t],source[m],costs)
                                for rule,z in zip('UF',values):
                                    rows[rule].append(z)
                        stats[q] = dict(U=tally(rows['U']),F=tally(rows['F']),
                                        star=sum(v[k][1] for k in w)>250000,full=len(v)==len(w))
                f = P/f'{ds}-{m}-{r}.json'
                save(f,dict(stats=stats,costs=price(costs)))
                files.append(f)
                print('Verified',ds,m,r,now())
    seal('verify',files+[P/'main.lock.json'])
