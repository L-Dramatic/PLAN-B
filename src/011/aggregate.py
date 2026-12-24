"""Private integer and rational checkpoints, independent of public reduction."""
from collections import defaultdict,Counter
from fractions import Fraction as F
from store import *
from curves import RATES,vertices,worst,differences,dot,EX
import planes


def reduce_cell(c):
    sums = defaultdict(Counter)
    samples = defaultdict(list)
    questions = set()
    cross = Counter()
    for b,name in blocks(c):
        for x in records(P/'repeat'/(name+'.csv')):
            q = x['qid']
            questions.add(q)
            v = {k:int(t) for k,t in x.items() if k not in ('cell','qid','side')}
            stop = next(t for n,t in [(4,'4'),(8,'5-8'),(16,'9-16'),(31,'17-31'),(32,'32')] if v['n']<=n)
            keys = ['all',q,x['side'],'block'+str(b),'n'+stop]
            if not v['old']:
                keys.append('new')
            if v['n']!=32:
                keys.append('short')
            for k in keys:
                sums[k].update(v)
                sums[k].update(rows=1,positive=int(v['gain']>0))
            p,g = [[v[m+str(i)] for i in range(1,5)] for m in 'PG']
            for k,z in [('P',v['P_T']),('G',v['G_T']),('P30',dot(p,(30,40,45,48))),
                        ('G30',dot(g,(30,40,45,48))),('delta30',v['delta30'])]:
                samples[k].append(z)
            cross[int(v['gain']>0),(v['delta30']>0)-(v['delta30']<0)] += 1
    total = sums['all']
    pp,gg = [[total[m+str(i)] for i in range(1,5)] for m in 'PG']
    D,z,loss = differences(pp,gg)
    assert D==[total[k] for k in ['D1','D2','D3']] and total['delta30']==z
    envelope = {}
    for r in RATES:
        assert set(vertices(r))==planes.points(r)
        rate,v = worst(pp,gg,r)
        assert (rate,v)==planes.solve(pp,gg,r)
        envelope[str(r)] = [rate,' '.join(map(str,v)) if v!='NA' else 'NA',len(vertices(r))]
    ranks = {}
    for k,s in samples.items():
        s.sort()
        ranks[k] = [s[(p*len(s)-1)//100] for p in [50,90,95,99]]
    def omit(qs):
        a = total['gain']-sum(sums[q]['gain'] for q in qs)
        b = total['P_T']-sum(sums[q]['P_T'] for q in qs)
        return F(a,b) if b else 'NA'
    order = sorted(questions,key=lambda q:(-sums[q]['gain'],q))
    assert len(order)==30 and all(sums[q]['rows']==200 for q in order)
    loo = {q:omit([q]) for q in order}
    rate = omit([])
    assert rate==envelope['4'][0]
    gates = [rate!='NA' and rate>=F(1,20),sums['A']['gain']>0,sums['B']['gain']>0,
             sum(sums[q]['gain']>0 for q in order)>=6,all(v!='NA' and v>=F(1,25) for v in loo.values())]
    keep = ['rows','P_T','G_T','W','gain','positive','risk','delta30','reverse','n','early','advance',
            'P_bursts','G_bursts']
    return dict(sums={k:[s[t] for t in keep] for k,s in sums.items()},keep=keep,ranks=ranks,
                cross=[cross[i,j] for i in (1,0) for j in (1,0,-1)],order=order,loo=loo,
                R=rate,gates=gates,rest=omit(order[:3]),envelope=envelope,loss=loss,
                primary=bool(c=='H4' and not total['old'] and all(gates)))


if __name__=='__main__':
    guard('verify')
    summary = {c:reduce_cell(c) for c in read(P/'paired.json')['cells']}
    h = summary['H4']
    system = (h['primary'] and len(summary)==4 and all(summary[c]['gates'][0] for c in ['A4','H1'])
              and h['envelope']['5/2'][0]!='NA' and h['envelope']['5/2'][0]>=F(1,20))
    save(P/'aggregate.json',dict(cells=summary,system=system))
    seal('aggregate',[P/'aggregate.json'])
    print('Independent checkpoints sealed',now())
