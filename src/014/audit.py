"""Audit compact intervals and per-slot recurrence, including intermediate promotion."""
def audit(z,o,q,labels,lengths):
    for key in ('n','winner','V','W','X','Z','confirm'):
        assert z[key]==o[key],key
    n = z['n']
    assert z['necessary']==list(labels[:n])
    assert z['ends'][:n]==o['ends'] and z['progress'][:n]==list(lengths[:n])
    assert z['consumed']==[max(z['ends'][:i+1]) for i in range(n)]
    assert q['n']==n and all(a<=b for a,b in zip(q['ends'],o['ends'],strict=True))
    assert len(z['starts'])<=n+1
    if n<len(labels):
        assert o['ledger'][-1][3]==(z['ends']+[None])[n]
    p = [0]*len(labels)
    tau = [0]*4
    t = mask = peak = 0
    launches = {}
    for start,h,c,seen,E,U,live,first,d,y,arrive in z['intervals']:
        assert start==t and seen==mask and h==sum(a<=t for a in o['confirm'])
        assert c==next((i for i in range(h) if not (mask>>i)&1),h)
        assert E==sum(p[:h]) and U==sum(p[h:]) and U*20<=E
        assert live==[i for i in range(h) if p[i]<lengths[i]][:4]
        k = len(live)
        assert 1<=k<=4 and d>0
        for i in live:
            launches.setdefault(i,t)
            p[i] += d
        if k<4 and h<len(labels) and p[h]<lengths[h]:
            assert first>=1 and E+k*first>=20*(U+1)
            assert first==1 or E+k*(first-1)<20*(U+1)
            assert 0<=y<=d and 20*(U+y)<=E+k*d
            assert y==d or 20*(U+y+1)>E+k*d
            if y:
                launches.setdefault(h,t+first-1)
                p[h] += y
        else:
            assert y==first==0
        assert all(p[i]<=lengths[i] for i in launches)
        assert arrive==[i for i in launches if not (mask>>i)&1 and p[i]==lengths[i]]
        for i in arrive:
            mask |= 1<<i
            assert z['ends'][i]==t+d
        tau[k-1] += d-y
        if y:
            tau[k] += y
        peak = max(peak,k+int(bool(y)))
        t += d
    assert list(launches.values())==z['starts'] and list(launches)==list(range(len(z['starts'])))
    assert tau==z['tau'] and sum(tau)==t==z['V']
    assert sum(p)==sum((i+1)*v for i,v in enumerate(tau))==z['W']+z['X']
    assert p[:len(launches)]==z['progress'] and 20*z['X']<=z['W']
    return peak
