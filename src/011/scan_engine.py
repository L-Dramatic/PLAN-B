# Adapted from PLAN-B 010 scan_engine.py (B/Q for prior synthetic checks only).
"""Engine L. Scan active jobs, recompute from returned labels and use minimum threshold distance."""
from functools import cache


@cache
def probability(a,b):
    size = a+b+1
    term = 1
    upper = 1
    for i in range(1,b+1):
        term = term*(size+1-i)//i
        upper += term
    return [2**size-upper,2**size]


def hit(a,b):
    x,y = probability(a,b)
    return (y-x)*20<y


@cache
def need(a,b):
    extra = 0
    while not hit(a+extra,b):
        extra += 1
    return extra


def tally(values):
    hist = {}
    for x in values:
        hist[x] = hist.get(x,0)+1
    levels = sorted(hist.values(),reverse=True)+[0,0]
    return levels[0],levels[1]


def authorize(launched,visible):
    a,b = tally(visible)
    missing = launched-len(visible)
    ok = launched in (0,1) or missing<need(a,b)
    audit = [launched,len(visible),a,b,missing,probability(a,b+missing),
             probability(a+missing,b),int(ok)]
    return ok,audit


def run(mode,draw,cap=32):
    time = 0
    slots = {}
    replies = {}
    times = []
    history = []
    finish = []
    votes = []
    clock = []
    rounds = []
    grants = gaps = pressure = high = 0
    for step in range(cap+1):
        if step:
            assert slots
            time = min(v[0] for v in slots.values())
        returned = []
        for pos in sorted(slots):
            if slots[pos][0]==time:
                _,answer = slots.pop(pos)
                replies[pos] = answer
                returned.append([pos,answer])
        prefix = len(votes)
        log = []
        stop = False
        for i in range(prefix+1,cap+1):
            if i not in replies:
                break
            votes.append(replies[i])
            times.append(time)
            a,b = tally(votes)
            log.append([i,a,b,probability(a,b)])
            if i==cap or (i>1 and hit(a,b)):
                stop = True
                break
        if not stop and len(votes)!=len(replies):
            gaps += 1
        old = len(clock)
        busy = len(slots)
        capacity = {'S0':1-busy,'B':0 if busy else 4,'P':4-busy,'G':4-busy,'Q':4-busy}[mode]
        examined = []
        if not stop:
            count = 0
            if mode in ('P','G'):
                known = list(replies.values()) if mode=='G' else votes
                size = len(known)
                d = min(cap-size,max(2-size,need(*tally(known))))
                count = min(capacity,cap-old,max(0,d-(old-size)))
                # Reconstruct every grant and the first refusal independently.
            audited = 0
            for j in range(old,min(old+capacity,cap)):
                if mode not in ('Q','S0'):
                    answers = list(replies.values()) if mode=='G' else votes
                    safe,note = authorize(j,answers)
                    if mode=='G':
                        other,_ = authorize(j,votes)
                        note.append(int(other))
                        pressure += int(safe and not other)
                    examined.append(note)
                    if not safe:
                        break
                    grants += 1
                audited += 1
            if mode in ('P','G'):
                assert count==audited
            else:
                count = audited
            # Simultaneous batch, even for zero service times.
            if count:
                rounds.append(time)
            for j in range(old,old+count):
                x,d = draw(j)
                clock.append(time)
                finish.append(time+d)
                slots[j+1] = (time+d,x)
        high = max(high,len(slots))
        history.append([time,returned,sum(2**(k-1) for k in replies),prefix,log,len(votes),busy,
                        2**old-1,examined,2**len(clock)-1,len(slots),int(stop)])
        if stop:
            break
    assert stop
    totals = [time-clock[j] if j+1 in slots else finish[j]-clock[j] for j in range(len(clock))]
    order = sorted(set(votes),key=lambda x:(-votes.count(x),votes.index(x)))
    edges = {}
    for left,right in zip(clock,finish):
        if left<min(time,right):
            edges[left] = edges.get(left,0)+1
            edges[min(time,right)] = edges.get(min(time,right),0)-1
    prev = level = 0
    tau = [0]*4
    for t in sorted(edges):
        if level:
            tau[level-1] += t-prev
        level += edges[t]
        prev = t
    assert level==0
    return dict(tau=tau,T=time,W=sum(totals),n=len(votes),winner=order[0],issued=len(clock),finished=len(replies),
                cancelled=len(slots),peak=high,bursts=len(rounds),holes=gaps,local=pressure,certified=grants,
                starts=clock,ends=finish,consumed=times,cut=sorted(slots),cost=totals,events=history)
