# Adapted from PLAN-B 012 primary.py. Only gated variants and Q1 are new.
"""Event jumps, explicit progress and cumulative speculative ledger.
One-based internal indices. The service clock owns all unrevealed outcomes.
"""
from functools import cache
from math import comb


@cache
def high(a,b):
    n = a+b+1
    return 20*sum(comb(n,j) for j in range(a+1)) > 19*(1<<n)


def pair(tally):
    a = b = 0
    for x in tally.values():
        if x>=a:
            a,b = x,a
        elif x>b:
            b = x
    return a,b


def close(h,cap,known):
    proof = []
    while h<cap:
        tally = {}
        count = 0
        for i in known:
            if i<=h:
                v = known[i]
                tally[v] = tally.get(v,0)+1
                count += 1
        a,b = pair(tally)
        u = h-count
        ok = h<2 or not high(a+u,b)
        proof.append([h,count,a,b,u,int(ok)])
        if not ok:
            break
        h += 1
    return h,proof


class Clock:
    def __init__(self,draw):
        self.draw = draw
        self.jobs = {}

    def open(self,i):
        self.jobs[i] = self.draw(i-1)

    def jump(self,live,progress,limit):
        left = {i:self.jobs[i][1]-progress[i] for i in live}
        step = min(left.values())
        if limit is not None:
            assert limit>0
            step = min(step,limit)
        return step,{i:self.jobs[i][0] for i in sorted(live) if left[i]==step}


def run(m,draw,cap=32):
    gate,_,action = m.partition('_')
    trigger = []
    if action:
        m = 'G'
    limited = m in ('F','R')
    clock = Clock(draw)
    h = 0 if m in ('G','F','R','Q1') else cap
    issued = c = E = S = U = t = B = L = 0
    live,done,votes = set(),{},{}
    progress,first,finish,pre = [0],[],[],[0]
    trace,consume = [],[]
    occupation = [0]*4
    new = {}
    mask = 0
    stopped = False
    while True:
        assert len(trace)<=2*cap+1
        old = h
        live.difference_update(new)
        for j,x in new.items():
            done[j] = x
            mask |= 1<<(j-1)
            finish[j-1] = t
        still = live.copy()
        paused = set(range(1,issued+1))-done.keys()-still
        assert len(paused)<=1
        permits = []
        promoted = 0
        if new or not trace:
            while True:
                while c<h and c+1 in done:
                    c += 1
                    consume.append(t)
                    v = done[c]
                    votes[v] = votes.get(v,0)+1
                    if c==cap or (c>=2 and high(*pair(votes))):
                        stopped = True
                        break
                if stopped or h==cap:
                    break
                updated,permits = close(h,cap,done)
                if h==updated:
                    break
                if issued>h:
                    promoted = h+1
                    E += U
                    U = 0
                h = updated
                # close has already reached its fixed point.
                while c<h and c+1 in done:
                    c += 1
                    consume.append(t)
                    v = done[c]
                    votes[v] = votes.get(v,0)+1
                    if c==cap or (c>=2 and high(*pair(votes))):
                        stopped = True
                        break
                break
            if not stopped and new and action and not trigger:
                if (gate=='D' and h>4) or (gate=='P4' and len(done)>=4):
                    # Record pre-dispatch state. Do not query clock or hidden replies.
                    trigger = [t,len(trace),len(done),h,c,E,len(live),mask,sorted(live)]
                    m = action
                    limited = m in ('F','R')
                    if m=='Q':
                        h = cap
            if not stopped:
                live.update(j for j in paused if j<=h)
                while issued<h and len(live)<(1 if m=='S0' else 4):
                    issued += 1
                    live.add(issued)
                    first.append(t)
                    finish.append(None)
                    progress.append(0)
                    pre.append(0)
                    clock.open(issued)
                if m=='Q1' and h<cap and issued==h and len(live)<4:
                    issued += 1
                    first.append(t)
                    finish.append(None)
                    progress.append(0)
                    pre.append(0)
                    clock.open(issued)
                    live.add(issued)
                if limited:
                    B = E//20
                    L = B-(S if m=='F' else U)
                    assert 0<=U<=S and L>=0
                    if L==0:
                        live.discard(h+1)
                    elif issued>=h and h<cap and h+1 not in done and len(live)<4:
                        if issued==h:
                            issued += 1
                            first.append(t)
                            finish.append(None)
                            progress.append(0)
                            pre.append(0)
                            clock.open(issued)
                        live.add(h+1)
        else:
            # A pure budget hit cannot refresh credit.
            assert limited and h+1 in live and L==0
            live.remove(h+1)
        if limited:
            assert issued<=h+1 and 0<=U<=S and B>=(S if m=='F' else U)
            assert E==sum(progress[:h+1]) and U==sum(progress[h+1:])
        pauses = sorted(still-live)
        resumes = sorted(live & paused)
        if stopped:
            assert not limited or h==c
            assert m!='G' or h==c
            live.clear()
        trace.append([t,list(new),mask,h,c,E,S,U,B,L,sorted(live),pauses,resumes,progress[1:],
                      mask&((1<<h)-1),promoted,int(stopped),permits])
        if stopped:
            break
        assert 1<=len(live)<=4
        trial = h+1 in live
        dt,new = clock.jump(live,progress,L if trial and limited else None)
        assert dt>=0
        occupation[len(live)-1] += dt
        t += dt
        for j in live:
            progress[j] += dt
        E += dt*(len(live)-trial)
        if trial:
            S += dt
            U += dt
            if limited:
                L -= dt
            pre[h+1] += dt
    return dict(trigger=trigger,n=c,winner=max(votes,key=votes.get),starts=first,ends=finish,consumed=consume,
                cost=progress[1:],pre=pre[1:],V=t,work=sum(progress),tau=occupation,events=trace,
                returned=[done.get(j) for j in range(1,issued+1)])
