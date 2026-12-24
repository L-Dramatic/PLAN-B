"""Independent reconstruction from paid occurrences and locked admission, including 006 diagnostics."""
from collections import Counter
from fractions import Fraction
from derivative import rank
from store import check


def payment(item,flow,parents,children,nr):
    lanes = item['paths']
    row = {}
    for lane in 'GI':
        path = lanes[lane]
        ids = path['paid']
        a = sum(parents[k][1] for k in ids)
        b = sum(children[k][1] for k in ids) if lane=='G' else 0
        check(a+b==path['cost']<=250000,'paid fees')
        j = 0
        overflow = None
        for pos,k in enumerate(flow,1):
            check(k in parents,'V')
            if k not in children:
                continue
            if j==len(ids):
                amount = parents[k][1]+(0 if lane=='I' else children[k][1])
                overflow = [pos,k,amount]
                check(a+b+amount>250000,'first excess')
                break
            check(k==ids[j],'paid identity')
            j += 1
        check(j==len(ids) and path['stop']==overflow and (nr or overflow),'stop')
        if nr:
            check(len(set(ids))==len(ids) and sorted(flow)==sorted(children),'NR unique')
            all_cost = sum(parents[k][1]+(children[k][1] if lane=='G' else 0) for k in children)
            check((not overflow)==(all_cost<=250000),'pool spend')
        info = dict(n=j,unique=len(set(ids)),parent=a,child=b,cost=a+b,remain=250000-a-b,
                    empty=int(not j),stop='budget' if overflow else 'exhausted',
                    exact_exhausted=int(not overflow and a+b==250000))
        row.update({lane+'_'+k:v for k,v in info.items()})
    i,g = (lanes[k]['paid'] for k in 'IG')
    check(i[:len(g)]==g,'prefix')
    return [parents[k][0] for k in i],[parents[k][0] for k in g],[children[k][0] for k in g],row


def group(left,right):
    tally = {}
    for a,b in zip(left,right,strict=True):
        tally.setdefault(a,[0,0,0])[0] += 1
        tally.setdefault(b,[0,0,0])[1] += 1
        if a==b:
            tally[a][2] += 1
    return list(tally),[list(v) for v in zip(*tally.values())] if tally else [[],[],[]]


def verify006(item,initial,left,right,labels,values,sets,g,old):
    tabs = {k:Counter(seq) for k,seq in [('I',initial),('P',left),('R',right)]}
    tabs['L'] = Counter(a for pair in zip(left,right) for a in pair)
    tabs['C'] = dict(zip(labels,values['C']))
    winners = {}
    for k,tab in tabs.items():
        check(list(tab.items())==list(item['scores'][k].items()),'ordered frequencies',k)
        best = max(tab.values(),default=0)
        winners[k] = [x for x,v in tab.items() if v==best]
    R,L = winners['R'],winners['L']
    winners['J'] = R if len(R)==1 else L
    peak = max((tabs['P'][x] for x in R),default=0)
    winners['X'] = [x for x in R if tabs['P'][x]==peak]
    check(winners==item['tops'],'006 tops')
    check([labels[j] for j in sets['C']]==winners['C'] and [labels[j] for j in sets['L']]==L,'tops')
    err = {}
    for k in 'IPRL':
        d = tabs[k]
        high = max((v for x,v in d.items() if x!=g),default=0)
        err[k] = {x for x in d if x!=g and d[x]==high}
        desc = dict(nvotes=sum(d.values()),distinct=len(d),cg=d[g],O=int(g in d),
                    wrong=high or 'NA',wtie=len(err[k]))
        old.update({k+'_'+key:v for key,v in desc.items()})
    for k,t in winners.items():
        old[k+'_in'] = int(g in t)
        old[k+'_top'] = len(t)
        old[k+'_U'] = str(Fraction(int(g in t),max(1,len(t))))
        old[k+'_F'] = int(next(iter(t),None)==g)
    for pair in 'PR PL RL IL IR IP XR XL XJ JR JL XI XC LC RC'.split():
        a,b = [winners[k] for k in pair]
        old[pair+'_set'] = int(sorted(a)!=sorted(b))
        old[pair+'_flip'] = int(a[:1]!=b[:1])
    overlap = int(bool(err['R']&err['L'])) if err['R'] and err['L'] else 'NA'
    rt = len(R)
    hit = overlap==1
    if g not in R:
        low,high = 0,0
    elif rt==1 or L==[g]:
        low,high = 1,1
    elif g not in L:
        low,high = 0,Fraction(int(not hit),rt if not tabs['P'][g] else 1)
    elif not tabs['P'][g] or not hit:
        low = high = Fraction(1,rt if not tabs['P'][g] else 1)
    else:
        low,high = Fraction(1,1+min(len(err['R']),len(err['L']))),Fraction(1,2)
    inter = len(set(R)&set(L))
    case = 4+int(inter>0)+int(inter==len(L)) if rt>=2 else (3 if not inter else 1+int(len(L)>1))
    match = [x for x,y in zip(left,right) if x==y]
    old.update(X_lo=str(low),X_hi=str(high),overlap=overlap,intersection=inter,P_peak=peak,
               peak_n=len(winners['X']),R_max=max(tabs['R'].values()),case=case,L_tie=int(len(L)>1),
               layer=1 if rt==1 else 2+int(len(set(right))<len(right)),agree=len(match),dg=match.count(g),
               shrink=int(len(winners['X'])<rt),rescue=int(rt>1 and g in winners['X'] and g not in L),
               loss=int(rt>1 and g in L and g not in winners['X']))
    check(old==item['row'],'006 row reconstruction',[k for k in set(old)|set(item['row']) if old.get(k)!=item['row'].get(k)])
    return winners


def evaluate(item,flow,v,w,nr,g):
    initial,left,right,old = payment(item,flow,v,w,nr)
    labels,(p,r,d) = group(left,right)
    h,num,scores,tops = rank(p,r,d)
    winners = verify006(item,initial,left,right,labels,scores,tops,g,old)
    final = {k:[labels[i] for i in t] for k,t in tops.items()}
    final['I'] = winners['I']
    row = {}
    for k,t in final.items():
        row[k+'_top'] = len(t)
        row[k+'_in'] = row[k+'_num'] = int(g in t)
        row[k+'_den'] = len(t) if g in t else 1
        row[k+'_F'] = int(next(iter(t),None)==g)
    for pair in ('LC','EZ','LE','ZC'):
        a,b = (final[k] for k in pair)
        change = a[0]!=b[0]
        row[pair+'_flip'] = int(change)
        row[pair+'_set'] = int(sorted(a)!=sorted(b))
        if len(a)==len(b)==1:
            kind = 'keep' if not change else 'loss' if a[0]==g else 'gain' if b[0]==g else 'wrong'
        elif len(a)==1:
            kind = 'enter'
        else:
            kind = 'break' if len(b)==1 else 'both'
        row[pair+'_kind'] = kind
    common = max(scores['L'])==max(p)+max(r)
    n = len(left)
    wmax = old['L_wrong'] if old['L_wtie'] else 0
    if wmax:
        a,b = (old[k+'_wrong'] if old[k+'_wtie'] else 0 for k in 'PR')
        possible = [n*wmax+6*i*(wmax-i) for i in range(wmax-b,a+1)]
        gold = n*old['L_cg']+6*old['P_cg']*old['R_cg']
        def grade(y):
            return str(Fraction(int(gold>=y),1+old['L_wtie']*int(gold==y)))
        lo,hi = grade(max(possible)),grade(min(possible))
    else:
        lo = hi = '1'
    row.update(n=n,m=old['agree'],candidates=len(set(left+right)),L_tie=int(old['L_top']>=2),
               common=int(common),same=int(winners['P']==winners['R'] and len(winners['P'])==1),
               small=int(old['L_distinct']<3),lo=lo,hi=hi)
    return dict(labels=labels,p=p,r=r,d=d,H=h,N=num,scores=scores,tops=tops,row=row)
