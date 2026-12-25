# Independent unit-step check adapted from 012.
"""Tiny synthetic-only oracle. No time jumps, quota refresh only on return."""
from math import comb
from functools import cache


@cache
def stop(a,b):
    z = a+b+1
    return sum(20*comb(z,i) for i in range(a+1))>19*(2**z)


def heads(tags):
    return (sorted([tags.count(t) for t in set(tags)],reverse=True)+[0,0])[:2]


def inspect(m,x,d,out):
    branch = m.split('_')
    waiting = len(branch)>1
    if waiting:
        m = 'G'
    cap = len(d)
    wall = ptr = read = spent = launched = 0
    horizon = cap if m in ('S0','Q') else 0
    running = set()
    returned = set()
    amount = [0]*cap
    escrow = 0
    budget = 0
    # Realize each unit. Trace is consulted only after calculating a decision.
    while True:
        arrived = {i for i in running if amount[i]==d[i]}
        if ptr==0 or arrived or (horizon in running and not budget and m!="Q1"):
            prior = horizon
            returned.update(arrived)
            running -= arrived
            prev = set(running)
            asleep = set(range(launched))-prev-returned
            terminal = False
            if not ptr or arrived:
                while True:
                    while read<horizon and read in returned:
                        read += 1
                        if read==cap or (read>=2 and stop(*heads(x[:read]))):
                            terminal = True
                            break
                    if terminal or horizon==cap:
                        break
                    seen = [x[j] for j in returned if j<horizon]
                    a,b = heads(seen)
                    if horizon>=2 and stop(a+horizon-len(seen),b):
                        break
                    horizon += 1
                if terminal:
                    running.clear()
                else:
                    if waiting and arrived:
                        if (branch[0]=='P4' and len(returned)>=4) or (branch[0]=='D' and horizon>4):
                            waiting = False
                            assert out['trigger'][:7]==[wall,ptr,len(returned),horizon,read,sum(amount),len(running)]
                            m = branch[-1]
                            if m=='Q':
                                horizon = cap
                    required = sorted(set(range(horizon))-returned)
                    running = set(required[:1 if m=='S0' else 4])
                    if m=='Q1' and len(running)<4 and horizon<cap and horizon not in returned:
                        running.add(horizon)
                    if m in ('F','R'):
                        escrow = sum(amount[:horizon])//20
                        budget = escrow-(spent if m=='F' else sum(amount[horizon:]))
                        if horizon<cap and len(running)<4 and horizon not in returned and budget>0:
                            running.add(horizon)
            else:
                running.remove(horizon)
            promotion = prior+1 if prior<horizon and prior<launched else 0
            launched = max(launched,1+max(running,default=-1))
            event = out['events'][ptr]
            assert event[0]==wall and event[1]==sorted(i+1 for i in arrived)
            assert event[3:10]==[horizon,read,sum(amount[:horizon]),spent,sum(amount[horizon:]),escrow,budget]
            assert event[10]==sorted(i+1 for i in running)
            assert event[11]==([] if terminal else sorted(i+1 for i in prev-running))
            assert event[12]==sorted(i+1 for i in running & asleep)
            assert event[13]==amount[:launched] and event[15]==promotion
            ptr += 1
            if terminal:
                assert ptr==len(out['events']) and read==out['n'] and out['V']==wall
                assert out['winner']==max(x[:read],key=x[:read].count)
                return
            if any(d[i]==amount[i] for i in running):
                continue
        assert running
        for j in running:
            amount[j] += 1
        if horizon in running:
            spent += 1
            if m!="Q1":
                budget -= 1
        wall += 1
