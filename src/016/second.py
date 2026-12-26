"""Independent residual-work clock and positional binary choices."""


def audit(fetch):
    active = {}
    begun,bill,log,done = [],[],[],[]
    time = step = 0
    while True:
        for j in range(len(begun),len(begun)+4-len(active)):
            begun.append(time)
            bill.append(0)
            d,get = fetch(j)
            active[j] = [d,get]
        dt = min(job[0] for job in active.values())
        time += dt
        step = step+1 if dt==0 else 0
        for i,job in active.items():
            bill[i] += dt
            job[0] -= dt
        batch = sorted(i for i in active if not active[i][0])
        for j in batch:
            done.append([j,active.pop(j)[1](),bill[j],time])
        log.append([time,step,batch])
        if len(done)>=4:
            break
    assert len(bill)<=7 and sum(bill)==4*time
    indices,labels,durations,ticks = map(list,zip(*done[:4]))
    first = sorted({labels.index(x) for x in labels})
    h = ''.join(str(first.index(labels.index(x))) for x in labels)
    u = 4-len(set(indices)&{0,1,2,3})
    state = dict(h=h,u=u,C4=sum(bill),equal=int(any(ticks[k]==ticks[k-1] for k in (1,2,3))),
                 zero=int(min(durations)==0),simultaneous=int(len(log[-1][2])>1),
                 crossing=int(len(done)!=4))
    for name,value in [('no','No'),('empty',''),('err','ERR')]:
        state[name] = int(labels.count(value)>0)
    if h in ('0011','0110','0101'):
        e = labels[0]
        l = labels[h.index('1')]
        sums = [sum(durations[i] for i in range(4) if labels[i]==k) for k in [e,l]]
        state.update(E=0,L=1,U='1/2',T=int(time<8192),R=int(h=='0110'),
                     I=int(min(done[:4],key=lambda v:v[0])[1]!=e),
                     S=int(sums[1]<sums[0]),G=int(sums[1]>sums[0]))
    else:
        e = sorted(labels,key=lambda x:(-labels.count(x),labels.index(x)))[0]
        l = None
        state.update(E=0,L=0,U=0,T=0,R=0,I=0,S=0,G=0)
    return dict(state=state,e=e,l=l,starts=begun,events=log,obs=done,paid=bill)
