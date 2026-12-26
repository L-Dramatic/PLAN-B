"""Online K. Zero-based slots. Only Clock may query draw and lengths."""
from math import comb
from functools import cache


@cache
def crosses(a,b):
    n = a+b+1
    return 20*sum(comb(n,i) for i in range(a+1))>19*(1<<n)


def possible(tally,unknown):
    a,b = (sorted(tally.values(),reverse=True)+[0,0])[:2]
    return crosses(a+unknown,b)


def ceiling(x,y):
    return -(-x//y)


class Clock:
    def __init__(self,draw):
        self.draw = draw
        self.opened = []
        self.starts = []

    def start(self,i,t):
        assert i==len(self.opened)
        label,length = self.draw(i)
        if type(length)!=int or length<=0:
            raise ValueError('positive integer lengths required')
        self.starts.append(t)
        self.opened.append((label,length))

    def advance(self,t,p,active,h,first,E,U):
        # Until a natural event the controller prescribes a deterministic
        # stream of actions. Only the clock can interrupt that stream.
        k = len(active)
        d = min(self.opened[i][1]-p[i] for i in active)
        y = 0
        if first and first<=d:
            if len(self.opened)==h:
                self.start(h,t+first-1)
            left = self.opened[h][1]-U
            assert left>0
            d = min(d,max(left,ceiling(20*(U+left)-E,k)))
            y = min(d,(E+k*d)//20-U)
            assert 1<=y<=min(d,left)
            p[h] += y
        assert d>0
        for i in active:
            p[i] += d
        indices = active+([h] if y else [])
        return d,y,{i:self.opened[i][0] for i in indices if p[i]==self.opened[i][1]}


def run(draw,m):
    clock = Clock(draw)
    t = h = n = 0
    p = [0]*m
    done,votes = {},{}
    ends = [None]*m
    tau = [0]*4
    intervals,confirmed,consumed = [],[],[]
    while True:
        # Quarantined returns are counted only after h advances.
        while True:
            while n<h and n in done:
                v = done[n]
                votes[v] = votes.get(v,0)+1
                n += 1
                consumed.append(t)
                if n==m or (n>=2 and possible(votes,0)):
                    assert n==h
                    issued = len(clock.starts)
                    assert issued<=n+1
                    W = sum(p[:n])
                    X = sum(p[n:])
                    return dict(n=n,W=W,X=X,V=t,Z=4*t+W+X,tau=tau,starts=clock.starts,
                                ends=ends[:issued],confirm=confirmed,consumed=consumed,
                                progress=p[:issued],winner=max(votes,key=votes.get),
                                necessary=[done[i] for i in range(n)],intervals=intervals)
            if h==m:
                break
            visible = {}
            for i,v in done.items():
                if i<h:
                    visible[v] = visible.get(v,0)+1
            if h>=2 and possible(visible,h-sum(visible.values())):
                break
            h += 1
            confirmed.append(t)
        remaining = [i for i in range(h) if i not in done]
        active = remaining[:4]
        k = len(active)
        assert k and len(intervals)<m
        for i in active:
            if len(clock.starts)==i:
                clock.start(i,t)
        E,U = sum(p[:h]),sum(p[h:])
        assert 20*U<=E
        eligible = k<4 and h<m and h not in done
        first = max(1,ceiling(20*(U+1)-E,k)) if eligible else 0
        mask = sum(1<<i for i in done)
        d,y,arrivals = clock.advance(t,p,active,h,first,E,U)
        assert arrivals
        tau[k-1] += d-y
        if y:
            tau[k] += y
        intervals.append([t,h,n,mask,E,U,active,first,d,y,list(arrivals)])
        t += d
        for i in arrivals:
            ends[i] = t
        done.update(arrivals)
