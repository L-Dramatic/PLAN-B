"""First reward access, old-round reconciliation and half-credit ledgers."""
from source import *
from actions import RULES
from collections import defaultdict,Counter
from fractions import Fraction as F
import csv

CATS = ('00','01','10','11')
MODES = ('main','noloop','tight')


def classify(qid,cell,pair,actions,Y):
    out = {}
    for mode,idx in zip(MODES,(None,2,3)):
        rows = {k:dict(qid=qid,cell=cell,mode=mode,cat=k,n=0,
                     **{r+t:0 for r in RULES for t in ('2','T')},better=0,worse=0) for k in CATS}
        for edge,a in zip(pair[0],actions[0],strict=True):
            if idx and not edge[idx]:
                continue
            x,y = Y[0][edge[0]],Y[1][edge[1]]
            r = rows[str(x)+str(y)]
            r['n'] += 1
            for k,p in zip(RULES,a,strict=True):
                r[k+'2'] += int(p==2)
                r[k+'T'] += int(p==1)
            d = (a[4]-a[3])*(y-x)
            r['better'] += max(0,d)
            r['worse'] += max(0,-d)
        out[mode] = rows
    window = []
    for j,side in enumerate('EL'):
        r = dict(qid=qid,cell=cell,side=side,all_pairs=len(pair[j+1]),discord=0,
                 **{k+t:0 for k in 'RCS' for t in ('W','T','allT')})
        for (u,v,_,_),acts in zip(pair[j+1],actions[j+1],strict=True):
            diff = Y[j][v]-Y[j][u]
            r['discord'] += abs(diff)
            for k,p in zip('RCS',acts,strict=True):
                r[k+'allT'] += int(p==1)
                if diff:
                    r[k+'W'] += int((p-1)*diff>0)
                    r[k+'T'] += int(p==1)
        window.append(r)
    return out,window


def reconcile(ids,shared,meta,pairs,actions,labels,link):
    prev = {v['qid']:v for v in csv.DictReader((PUB/'ledger.csv').open(encoding='utf8'))}
    assert len(prev)==4978 and set(prev)==set(link.values())
    data,info = {},[]
    w,t,n,m,upper = 0,0,0,0,0
    total = F(0)
    for q in shared:
        qid = link[q]
        e,l = (side[q] for side in ids)
        cell = half(e[0])+half(l[0])
        y = labels[e],labels[l]
        v = prev[qid]
        assert (cell,sum(y[0]),sum(y[1]))==(v['cell'],int(v['nE']),int(v['nL']))
        upper += int(all(0<sum(k)<16 for k in y))
        result = data[qid] = classify(qid,cell,pairs[q],actions[q],y)
        a = result[0]['main']['11']
        W,T,N = a['R2'],a['RT'],a['n']
        assert [W,T,N-W-T]==[int(v['match'+k]) for k in 'WDL']
        w,t,n = w+W,t+T,n+N
        if N:
            m += 1
            total += F(2*W+T,2*N)
        u,b = len(meta[e][0]),len(meta[l][0])
        same = pairs[q][-1]
        reason = 'included' if pairs[q][0] else 'empty_side' if not u*b else 'same' if u*b==same else 'length'
        info.append(dict(qid=qid,cell=cell,keptE=u,keptL=b,same=same,reason=reason))
    j = 100*(total/m-F(1,2))
    assert (m,n,w,t,n-w-t,upper)==(1052,7732,7554,0,178,2363)
    assert j==F(read(PUB/'inputs.json')['audit']['verified']['J'])
    return data,sorted(info,key=lambda r:r['qid']),dict(shared=len(shared),dual=m,pairs=n,W=w,T=t,L=n-w-t,upper=upper,J=j)


def run():
    cfg = guard('bridge')
    assert sha(PUB/'ledger.csv')==cfg['history']['pins']['ledger.csv']
    ids,index,shared,refs = load('groups.bin')
    meta,pairs = load('eligible.bin')
    actions = load('actions.bin')
    labels = {}
    dup = {}
    for s in STEPS:
        k = 0
        for score,acc in batches('reward',s):
            assert score.to_pylist()==acc.to_pylist()
            for j in range(0,len(score),16):
                ys = score.slice(j,16).to_pylist()
                assert all(y in (0,1) for y in ys)
                labels[s,k] = list(map(int,ys))
                for ident,y in zip(meta[s,k][1],ys,strict=True):
                    key = index[s,k],ident
                    assert dup.setdefault(key,y)==y
                k += 1
    assert len(labels)==32768
    data,info,audit = reconcile(ids,shared,meta,pairs,actions,labels,load('qid.bin'))
    dump('labels.bin',labels)
    dump('ledger.bin',(data,info))
    save(P/'anchors.json',audit)
    lock('reward',['labels.bin','ledger.bin','anchors.json','reward.access'],'bridge')


if __name__=='__main__':
    run()
