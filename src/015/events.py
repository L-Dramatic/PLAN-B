"""Four active slots. The simulator alone handles hidden service and outcomes."""


class Clock:
    def __init__(self,draw):
        self.draw = draw
        self.jobs = {}

    def start(self,i):
        answer,length = self.draw(i)
        assert type(length)==int and length>=0
        self.jobs[i] = [length,answer]

    def advance(self):
        dt = min(x[0] for x in self.jobs.values())
        for v in self.jobs.values():
            v[0] -= dt
        batch = sorted(i for i,v in self.jobs.items() if v[0]==0)
        return dt,[(i,self.jobs.pop(i)[1]) for i in batch]


def vote(xs):
    names,counts = {},{}
    pattern = []
    for v in xs:
        pattern.append(str(names.setdefault(v,len(names))))
        counts[v] = counts.get(v,0)+1
    win = max(counts,key=counts.get)
    return win,int(list(counts.values()).count(counts[win])>1),''.join(pattern)


def run(draw):
    clock = Clock(draw)
    live,order,events = set(),[],[]
    paid,labels = [0]*32,[None]*32
    starts = []
    t = step = mask = 0
    boundary = None
    while len(order)<32:
        while len(live)<4 and len(starts)<32:
            i = len(starts)
            starts.append(t)
            live.add(i)
            clock.start(i)
        dt,arrivals = clock.advance()
        t += dt
        step = 0 if dt else step+1
        for i in live:
            paid[i] += dt
        batch = []
        for i,v in arrivals:
            live.remove(i)
            mask |= 1<<i
            labels[i] = v
            batch.append(i)
        order.extend(batch)
        events.append([t,step,batch,len(starts),mask])
        if boundary is None and len(order)>=4:
            top = order[:4]
            a,tie,h = vote([labels[i] for i in top])
            state = [h,sum(i>=4 for i in top)]
            boundary = dict(state=state,a4=a,tie4=tie,C4=sum(paid),V4=t,paid=paid[:len(starts)],
                            crossing=int(len(order)>4),simultaneous=int(len(batch)>1),
                            arrived=len(order),at=len(events))
            assert sum(paid)==4*t and max(top)<=6
            # This is the stop action. Continue in the same execution state.
    w,tie,_ = vote(labels)
    first,tie0,h0 = vote(labels[:4])
    return dict(**boundary,a32=w,tie32=tie,original=first,tie0=tie0,h0=h0,
                C32=sum(paid),starts=starts,events=events,order=order,labels=labels,fees=paid)
