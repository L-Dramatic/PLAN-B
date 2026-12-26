"""Slow synthetic-only oracles: integer ticks, ordered draws and LP vertices."""
from fractions import Fraction as F
from itertools import permutations,product
from collections import Counter,defaultdict


def tick(x,L):
    live = {}
    starts,order,events = [],[],[]
    paid = [0]*32
    time = micro = 0
    state = None
    while len(order)<32:
        while len(starts)<32 and len(live)<4:
            j = len(starts)
            starts.append(time)
            live[j] = L[j]
        if min(live.values()):
            time += 1
            micro = 0
            for j in live:
                live[j] -= 1
                paid[j] += 1
        else:
            micro += 1
        arrivals = sorted(i for i,t in live.items() if not t)
        if not arrivals:
            continue
        for i in arrivals:
            del live[i]
        order += arrivals
        events.append([time,micro,arrivals,len(starts),sum(1<<i for i in order)])
        if state is None and len(order)>=4:
            labels = [x[i] for i in order[:4]]
            seen = list(dict.fromkeys(labels))
            state = [''.join(str(seen.index(y)) for y in labels),sum(i>3 for i in order[:4])]
            cost = sum(paid)
            w = max(labels,key=labels.count)
            payments = paid[:len(starts)]
    return dict(state=state,C4=cost,C32=sum(paid),paid=payments,starts=starts,events=events,
                order=order,a4=w,a32=max(x,key=x.count))


def draws(tags,g):
    counts = defaultdict(lambda:[0,0])
    for draw in permutations(tags,4):
        seen = list(dict.fromkeys(draw))
        code = ''.join(str(seen.index(v)) for v in draw)
        choice = max(draw,key=draw.count)
        counts[code][0] += int(choice==g)
        counts[code][1] += 1
    return counts


def vertices(pairs,b):
    best = F(0)
    for bits in product((0,1),repeat=len(pairs)):
        paid = sum(t*c for t,(c,d) in zip(bits,pairs))
        if paid>b:
            continue
        val = sum(t*d for t,(c,d) in zip(bits,pairs))
        best = max(best,F(val))
        for t,(c,d) in zip(bits,pairs):
            if not t and c>0 and paid<b<paid+c:
                best = max(best,val+F((b-paid)*d,c))
    return best
