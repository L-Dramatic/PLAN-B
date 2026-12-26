"""Direct full run with a completion heap. No stop decision or event code imported."""
from heapq import heappush,heappop
from collections import Counter


def verdict(x):
    counts = Counter(x)
    best = max(counts.values())
    leaders = {z for z,n in counts.items() if n==best}
    return next(z for z in x if z in leaders),int(len(leaders)>1)


def encode(x):
    representatives = sorted({x.index(v) for v in x})
    return ''.join(str(representatives.index(x.index(v))) for v in x)


def full(x,L):
    assert len(x)==len(L)==32
    assert all(type(v)==int and v>=0 for v in L)
    queue,events,starts,order = [],[],[],[]
    instant = micro = issued = 0
    while issued<32 or queue:
        for _ in range(min(4-len(queue),32-issued)):
            v = L[issued]
            starts.append(instant)
            heappush(queue,(instant+v,0 if v else micro+1,issued))
            issued += 1
        instant,micro = queue[0][:2]
        batch = []
        while queue and queue[0][:2]==(instant,micro):
            batch.append(heappop(queue)[2])
        order += batch
        events.append([instant,micro,batch,issued,sum(2**i for i in order)])
    j = next(i for i,e in enumerate(events) if e[-1].bit_count()>=4)
    time,_,final,m,seen = events[j]
    paid = [min(time-starts[i],L[i]) for i in range(m)]
    answers = [x[i] for i in order[:4]]
    a,t = verdict(answers)
    winner,tie = verdict(x)
    original,tie0 = verdict(x[:4])
    k = seen.bit_count()
    return dict(state=[encode(answers),4-len(set(order[:4])&{0,1,2,3})],
        a4=a,tie4=t,C4=sum(paid),V4=time,paid=paid,crossing=int(k>4),
        simultaneous=int(len(final)>=2),arrived=k,at=j+1,
        a32=winner,tie32=tie,original=original,tie0=tie0,h0=encode(x[:4]),
        C32=sum(L),starts=starts,events=events,order=order,labels=x,fees=L)
