"""Completion heap. The policy receives exactly four completed observations."""
from heapq import heappush,heappop
from collections import Counter


def decide(obs):
    order = [x[0] for x in obs]
    x = [v[1] for v in obs]
    levels = {}
    h = ''.join(str(levels.setdefault(a,len(levels))) for a in x)
    u = sum(j>=4 for j in order)
    c = 4*obs[3][3]
    freq = Counter(x)
    e = max(freq,key=freq.get)
    l = None
    choice = dict.fromkeys('TELURISG',0)
    if sorted(freq.values())==[2,2]:
        e,l = list(levels)
        repeated = next(a for j,a in enumerate(x) if a in x[:j])
        diff = sum(v[2]*(1 if v[1]==e else -1) for v in obs)
        choice.update(T=int(c<32768),L=1,U='1/2',R=int(repeated==l),
                      I=int(x[order.index(min(order))]==l),S=int(diff>0),G=int(diff<0))
    flags = dict(no=int('No' in x),err=int('ERR' in x),empty=int('' in x),
                 zero=int(any(v[2]==0 for v in obs)),equal=int(len(set(v[3] for v in obs))<4))
    return dict(h=h,u=u,C4=c,**flags,**choice),e,l


def run(start):
    q,starts,events,obs = [],[],[],[]
    t=m=0
    while len(obs)<4:
        while len(q)<4:
            j = len(starts)
            assert j<7
            starts.append(t)
            length,reveal = start(j)
            heappush(q,(t+length,0 if length else m+1,j,length,reveal))
        t,m = q[0][:2]
        batch = []
        while q and q[0][:2]==(t,m):
            _,_,j,d,reveal = heappop(q)
            batch.append(j)
            obs.append([j,reveal(),d,t])
        events.append([t,m,batch])
    paid = [t-s for s in starts]
    for i,_,cost,_ in obs:
        paid[i] = cost
    state,e,l = decide(obs[:4])
    assert sum(paid)==state['C4']
    state.update(crossing=int(len(obs)>4),simultaneous=int(len(batch)>1))
    return dict(state=state,e=e,l=l,starts=starts,events=events,obs=obs,paid=paid)
