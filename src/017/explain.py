"""Anonymous sufficient statistics, summed within target before publication."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from integral import D,Q
from domain import universe,text


def share(win,g):
    return 840//len(win) if g in win else 0


def aggregate(data,proofs):
    zs = universe()[0]
    out = []
    for c in 'HA':
        totals = [Counter(),Counter()]
        for q in data[c]:
            for test in (0,1):
                totals[test].update(proofs[q,bool(test)][0])
        for idx,z in enumerate(zs):
            for g in sorted(set(z)|{(0,0)}):
                out.append(dict(target=c,zid=idx,g4=g[0],g1=g[1],mass=totals[0][z,g],safe=totals[1][z,g]))
    return out


def by_pattern(transfer,marked,source):
    zs,_,_,winners = universe()
    tables = defaultdict(list)
    for r in transfer:
        t,i,j = r['target'],r['B'],r['P']
        bins = {('gold',k):[0]*4 for k in ('none','only4','only1','both')}
        bins.update({('change',k):[0]*4 for k in ('same','unique','tie')})
        bins.update({('pattern',k):[0]*4 for k in range(len(zs))})
        special = [0]*4
        full,safe = Counter(),Counter()
        for row in marked:
            if row['target']!=t:
                continue
            idx = row['zid']
            g = row['g4'],row['g1']
            n,f = row['mass'],row['safe']
            assert 0<=f<=n
            full[idx,g] = n
            safe[idx,g] = f
            a,b = winners[i][idx],winners[j][idx]
            group = ('none','only4','only1','both')[int(g[0]>0)+2*int(g[1]>0)]
            event = 'same' if a==b else 'unique' if len(a)==len(b)==1 else 'tie'
            x,y = share(a,g),share(b,g)
            delta = [n,n*x,n*y,f*(y-x)]
            for k in [('gold',group),('change',event),('pattern',idx)]:
                bins[k] = [v+w for v,w in zip(bins[k],delta)]
            # Loss of credit on a correct single-source answer with a shared wrong winner.
            if group in ('only4','only1') and x>y and any(u*v>0 for u,v in b):
                special = [v+w for v,w in zip(special,delta)]
        for sid,w in enumerate(winners):
            full_mass = sum(n*share(w[idx],g) for (idx,g),n in full.items())
            safe_mass = sum(n*share(w[idx],g) for (idx,g),n in safe.items())
            assert (full_mass,safe_mass)==source[t,sid]
        for axis in ['change','gold','pattern']:
            mass,a,b,clean = map(sum,zip(*(v for (kind,k),v in bins.items() if kind==axis)))
            assert mass==30*D and a==source[t,i][0] and b==source[t,j][0]
            assert F(100*clean,30*Q)==r['clean']
        bins['loss','single_to_wrong_shared'] = special
        for (axis,k),(n,x,y,f) in bins.items():
            tables[axis].append(dict(target=t,group=k,mass=n,probability=F(n,30*D),B840=x,P840=y,
                delta840=y-x,pp=F(100*(y-x),30*Q),safe_delta840=f))
    return tables


def examples(data,proofs,transfer):
    zs,_,_,win = universe()
    rows = []
    for r in transfer:
        t = r['target']
        for idx,z in enumerate(zs):
            diff = {}
            a,b = win[r['B']][idx],win[r['P']][idx]
            for q in data[t]:
                m = proofs[q,False][0]
                diff[q] = sum(m[z,g]*(share(b,g)-share(a,g)) for g in set(z))
            for sign,k in [(1,'positive'),(-1,'negative')]:
                ids = sorted((q for q,v in diff.items() if sign*v>0),key=lambda q:(-diff[q]*sign,q))
                rows.append(dict(target=t,zid=idx,case=k,qid=ids[0] if ids else 'NA',
                                 count=len(ids),B_win=text(a),P_win=text(b)))
    return rows


def totals(data):
    return {(c,i):(sum(r[0][i] for r in group.values()),sum(r[1][i] for r in group.values()))
            for c,group in data.items() for i in range(len(universe()[2]))}


def cost_table(info,transfer):
    out = []
    for r in transfer:
        c = r['target']
        t = [x for x in info if x['target']==c]
        assert len(t)==30
        paid4,paid1 = (sum(F(x[name]) for x in t)/30 for name in ('work4','work1'))
        abnormal = sum(D-x['safe'] for x in t)
        out.append(dict(target=c,questions=30,work4=paid4,work1=paid1,coverage=F(sum(x['hit'] for x in t),30*D),
            trigger=abnormal,probability=F(abnormal,30*D),G=r['G'],clean=r['clean'],removed=r['G']-r['clean']))
    return out
