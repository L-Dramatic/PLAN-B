"""Side-effect free event checks. Only called after actions, never a policy input."""


def pilot(g):
    order,meta = [],{}
    for j,e in enumerate(g['events']):
        t,new,mask,h,c,E = e[:6]
        order.extend(new)
        assert mask.bit_count()==len(order)
        if not j:
            continue
        busy = sorted(set(g['events'][j-1][10])-set(new))
        if len(order)>=4 and 'd' not in meta:
            meta['first'] = order[:4]
            meta['d'] = len({g['returned'][k-1] for k in order[:4]})
            meta['arrivals'] = len(order)
        if not e[16]:
            state = [t,j,len(order),h,c,E,len(busy),mask,busy]
            if h>4:
                meta.setdefault('D',state)
            if len(order)>=4:
                meta.setdefault('P4',state)
    assert 'd' in meta
    return meta


def check_path(name,a,g,s,meta):
    gate = name.split('_')[0]
    kind = name.split('_')[-1]
    assert a['trigger']==meta.get(gate,[])
    if a['trigger']:
        t,i,k,h,c,E,busy,mask,live = a['trigger']
        assert a['events'][:i]==g['events'][:i]
        left,right = a['events'][i],g['events'][i]
        assert left[:3]==right[:3] and left[4:8]==right[4:8] and left[17]==right[17]
        assert [t,k,h,c,E,mask]==[left[0],left[2].bit_count(),
                                    right[3],left[4],left[5],left[2]]
        assert left[3]==right[3] or kind=='Q'
        assert sorted(set(a['events'][i-1][10])-set(left[1]))==live and len(live)==busy
        prior = len(a['events'][i-1][13])
        assert left[13][:prior]==right[13][:prior]
        if kind in ('R','F'):
            assert left[8]==left[9]==E//20
    elif gate in ('P4','D'):
        assert all(a[k]==g[k] for k in g if k!='trigger')
    n,w = s['n'],s['work']
    assert n==a['n']==len(a['consumed']) and s['winner']==a['winner']
    assert a['returned'][:n]==s['returned'] and a['cost'][:n]==s['cost']
    assert None not in a['ends'][:n] and a['V']==max(a['ends'][:n])
    assert a['starts']==sorted(a['starts']) and len(a['starts'])==len(a['ends'])==len(a['cost'])
    assert a['work']==sum(a['cost'])==sum(i*t for i,t in enumerate(a['tau'],1))
    assert a['V']==sum(a['tau']) and max(len(e[10]) for e in a['events'])<=4
    extra = a['work']-w
    assert extra==sum(a['cost'][n:])>=0
    if kind!='Q':
        assert len(a['starts'])<=n+1 and a['events'][-1][3]==n
        assert a['events'][-1][7]==extra and a['events'][-1][5]==w
        assert a['events'][-1][6]==sum(a['pre'])
    if kind in ('F','R'):
        assert 20*extra<=w and (kind!='F' or 20*sum(a['pre'])<=w)
        assert a['V']<=g['V']
        assert 41*max(0,4*(a['V']-g['V'])+extra)<=4*g['V']+w
    if gate in ('D','P4') and n==4:
        assert not a['trigger'] and a['V']==g['V'] and a['work']==w
    if kind in ('Q1','Q'):
        assert all(not e[11] and not e[12] for e in a['events'])
