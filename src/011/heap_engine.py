# Adapted from PLAN-B 010 heap_engine.py (B/Q for prior synthetic checks only).
"""Engine H. A clock owns deadlines. Dispatch only sees a permitted tally."""
from math import comb
from functools import cache
from heapq import heappop,heappush


@cache
def ratio(a,b):
    n = a+b+1
    return [sum(comb(n,j) for j in range(a+1)),1<<n]


def crosses(a,b):
    x,y = ratio(a,b)
    return 20*x>19*y


def leaders(freq):
    first = second = 0
    for value in freq.values():
        if value>=first:
            first,second = value,first
        elif value>second:
            second = value
    return first,second


def admit(sent,known,counts):
    a,b = leaders(counts)
    u = sent-known
    ok = sent<2 or not crosses(a+u,b)
    return ok,[sent,known,a,b,u,ratio(a,b+u),ratio(a+u,b),int(ok)]


def run(mode,draw,cap=32):
    queue,starts,ends,used,events = [],[],[],[],[]
    registered,seen,done = {},{},{}
    t = mask = peak = launches = holes = passes = local = 0
    winner = None
    ended = False
    tau = [0]*4
    while not ended:
        if len(events)>cap:
            raise AssertionError('no progress')
        arrivals = []
        if queue:
            tau[len(queue)-1] += queue[0][0]-t
            t = queue[0][0]
            while queue and queue[0][0]==t:
                _,j,x = heappop(queue)
                mask |= 1<<j
                done[j] = x
                seen[x] = seen.get(x,0)+1
                arrivals.append([j+1,x])
        prior = len(used)
        consumed = []
        while len(used) in done:
            x = done[len(used)]
            registered[x] = registered.get(x,0)+1
            used.append(t)
            a,b = leaders(registered)
            consumed.append([len(used),a,b,ratio(a,b)])
            if len(used)==cap or (len(used)>=2 and crosses(a,b)):
                winner = max(registered,key=registered.get)
                ended = True
                break
        c = len(used)
        before = len(starts)
        active = len(queue)
        if not ended and len(done)>c:
            holes += 1
        tests = []
        # The wave barrier is checked only on entry, never between reservations.
        if not ended and not (mode=='B' and active):
            while len(starts)<cap and len(queue)<(1 if mode=='S0' else 4):
                j = len(starts)
                if mode in ('B','P','G'):
                    if mode=='G':
                        ok,trace = admit(j,len(done),seen)
                        prefix_ok,_ = admit(j,c,registered)
                        trace.append(int(prefix_ok))
                        if ok and not prefix_ok:
                            local += 1
                    else:
                        ok,trace = admit(j,c,registered)
                    tests.append(trace)
                    if not ok:
                        break
                    passes += 1
                # Read only after authorization, do not reveal until next microstep.
                starts.append(t)
                label,length = draw(j)
                ends.append(t+length)
                heappush(queue,(t+length,j,label))
        peak = max(peak,len(queue),active)
        launches += int(len(starts)>before)
        events.append([t,arrivals,mask,prior,consumed,c,active,(1<<before)-1,
                       tests,(1<<len(starts))-1,len(queue),int(ended)])
        if not ended and not queue:
            raise AssertionError('stuck')
    cut = [j+1 for j,v in enumerate(ends) if v>t]
    cost = [min(v,t)-s for s,v in zip(starts,ends)]
    return dict(tau=tau,T=t,W=sum(cost),n=len(used),winner=winner,issued=len(starts),finished=len(done),
                cancelled=len(cut),peak=peak,bursts=launches,holes=holes,local=local,certified=passes,
                starts=starts,ends=ends,consumed=used,cut=cut,cost=cost,events=events)
