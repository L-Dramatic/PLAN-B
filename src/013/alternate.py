# Adapted from PLAN-B 012 alternate.py. Only gated variants and Q1 are new.
"""Independent countdown scan. Rebuild service from half-open intervals."""
from functools import cache
from collections import Counter,defaultdict


@cache
def hit(a,b):
    n = 1+a+b
    term = tail = 1
    for j in range(1,b+1):
        term = term*(n-j+1)//j
        tail += term
    return tail*20 < 2**n


@cache
def distance(a,b):
    d = 0
    while not hit(a+d,b):
        d += 1
    return d


def top(xs):
    return (sorted(Counter(xs).values(),reverse=True)+[0,0])[:2]


def bound(start,returned,cap):
    proof = []
    size = start
    while size<cap:
        tags = [returned[j] for j in returned if j<size]
        k = len(tags)
        a,b = top(tags)
        d = min(cap-k,max(2-k,distance(a,b)))
        nxt = k+d
        # Until the next quarantined completion the tally is fixed.
        end = min([i+1 for i in returned if i>=size]+[nxt,cap])
        if nxt<=size:
            proof.append([size,k,a,b,size-k,0])
            break
        for j in range(size,end):
            proof.append([j,k,a,b,j-k,1])
        size = end
    return size,proof


def interval_totals(parts,n):
    cost = [0]*n
    spec = [0]*n
    edges = defaultdict(int)
    for job,l,r,early in parts:
        cost[job] += r-l
        if early:
            spec[job] += r-l
        if r!=l:
            edges[l] += 1
            edges[r] -= 1
    tau = [0]*4
    last = level = 0
    for moment in sorted(edges):
        if moment!=last:
            assert 1<=level<=4
            tau[level-1] += moment-last
        last = moment
        level += edges[moment]
    assert level==0
    return cost,spec,tau


def run(m,draw,cap=32):
    requested = m.split('_')
    deferred = len(requested)==2
    if deferred:
        m = 'G'
    change = []
    jobs,segments,results,receipts = [],[],{},[]
    active = []
    begin,finish,history = [],[],[]
    now = quota = credit = 0
    known = cap if m in ('S0','Q') else 0
    width = 1 if m=='S0' else 4
    votes = []
    done = False
    executed = []
    tentative = []
    while not done:
        prev = known
        if history:
            speculative = known in active
            elapsed = min(jobs[i][1] for i in active)
            if speculative and m!="Q1":
                elapsed = min(elapsed,credit)
            for j in active:
                jobs[j][1] -= elapsed
                executed[j] += elapsed
                segments.append((j,now,now+elapsed,j>=known))
                if j>=known:
                    tentative[j] += elapsed
                    if m!="Q1":
                        credit -= elapsed
            now += elapsed
        arriving = [i for i in active if jobs[i][1]==0]
        for j in arriving:
            results[j] = jobs[j][0]
            finish[j] = now
        old = [j for j in active if j not in results]
        suspended = [j for j in range(len(jobs)) if j not in old and j not in results]
        promoted = 0
        audit = []
        def consume():
            while len(votes)<known and len(votes) in results:
                votes.append(results[len(votes)])
                receipts.append(now)
                if len(votes)==cap or (len(votes)>1 and hit(*top(votes))):
                    return True
            return False
        natural = bool(arriving) or not history
        if natural:
            done = consume()
            if not done:
                known,audit = bound(prev,results,cap)
                if known>prev and prev<len(jobs):
                    promoted = prev+1
                done = consume()
        if deferred and arriving and not done:
            eligible = (known>=5 if requested[0]=='D' else len(results)>3)
            if eligible:
                change = [now,len(history),len(results),known,len(votes),sum(executed),
                          len(old),sum(2**j for j in results),[j+1 for j in old]]
                deferred = False
                m = requested[-1]
                if m=='Q':
                    known = cap
        e = sum(executed[:known])
        s = sum(tentative)
        u = sum(executed[known:])
        planned = []
        if not done:
            for i in range(known):
                if i not in results and len(planned)<width:
                    planned.append(i)
            if m=='Q1' and len(planned)<4 and known not in results and known<cap:
                planned.append(known)
            if natural and m in ('F','R'):
                quota = e//20
                debit = sum(tentative) if m=='F' else sum(tentative[known:])
                credit = quota-debit
                assert 0<=u<=s and credit>=0
                if known<cap and known not in results and credit and len(planned)<4:
                    planned.append(known)
            assert planned
        for j in planned:
            if j>=len(jobs):
                assert j==len(jobs)
                begin.append(now)
                finish.append(None)
                jobs.append(list(draw(j)))
                tentative.append(0)
                executed.append(0)
        mask = sum(2**i for i in results)
        revealed = sum(2**i for i in results if i<known)
        paused = [] if done else [i+1 for i in old if i not in planned]
        resumed = [j+1 for j in planned if j in suspended]
        history.append([now,[i+1 for i in arriving],mask,known,len(votes),e,s,u,quota,credit,
                        [i+1 for i in planned],paused,resumed,executed.copy(),revealed,promoted,int(done),audit])
        active = planned
        assert len(history)<=2*cap+2
    charges,early,tau = interval_totals(segments,len(jobs))
    assert executed==charges and tentative==early and sum(tau)==now
    result = dict(trigger=change,n=len(votes),winner=min(set(votes),key=lambda x:(-votes.count(x),votes.index(x))),
                  starts=begin,ends=finish,consumed=receipts,cost=charges,pre=early,V=sum(tau),
                  work=sum(charges),tau=tau,events=history,returned=[results.get(i) for i in range(len(jobs))])
    return result,segments
