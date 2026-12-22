"""第二程序独立计算三个确定性规则与事后竞争分解。"""
from fractions import Fraction as F


def assess(groups,g,engine):
    left = [pair[0] for pair in groups]
    right = [pair[1] for pair in groups]
    n = len(left)
    seq = []
    counts = {}
    for x,y in groups:
        for a in (x,y):
            if a not in counts:
                seq.append(a)
                counts[a] = [0,0]
            counts[a][0] += 1
        counts[x][1] += int(x==y)
    row = {'groups':n,'distinct':len(counts),'agree':sum(d for c,d in counts.values()),
           'empty':int(n==0),'absent':int(g not in counts),'no_wrong':int(not (set(seq)-{g}))}
    score = {m:{} for m in 'LCE'}
    for k,(c,d) in counts.items():
        score['L'][k] = c
        score['C'][k] = c+6*d
        score['E'][k] = n*c+6*left.count(k)*right.count(k)
    ranked = {m:sorted(seq,key=lambda k:-v[k]) for m,v in score.items()}
    top = {}
    for m,rank in ranked.items():
        winners = [k for k in rank if score[m][k]==score[m][rank[0]]]
        top[m] = winners
        row[m+'_top'] = len(winners)
        row[m+'_in'] = int(g in winners)
        row[m+'_U'] = F(1,len(winners)) if g in winners else F()
        row[m+'_F'] = F(int(rank[:1]==[g]))
    u,f,uc,fc = engine.solve(left,right,seq,g)
    row.update(RND_U=u,RND_F=f)
    for pair in ['LC','CE','LE']:
        a,b = pair
        row[pair+'_change'] = int(ranked[a][:1]!=ranked[b][:1])
        row[pair+'_set_change'] = int(set(top[a])!=set(top[b]))
    row['category'] = {1:'G',-1:'H',0:'wrong_diff' if row['LC_change'] else 'unchanged'}[
        row['C_F']-row['L_F']]
    row['cg'],row['dg'] = counts.get(g,[0,0])
    row['both_unique'] = int(row['L_top']==1 and row['C_top']==1)
    row['H_type'] = 'NA'
    for key in ['cb','cw','db','dw','ML','MC','J','same_rival']:
        row[key] = 'NA'
    if g in counts and len(seq)>1:
        b,w = [next(x for x in ranked[m] if x!=g) for m in 'LC']
        row['same_rival'] = int(b==w)
        row['cb'],row['db'] = counts[b]
        row['cw'],row['dw'] = counts[w]
        row['ML'] = score['L'][g]-score['L'][b]
        row['MC'] = score['C'][g]-score['C'][w]
        row['J'] = row['cw']-row['cb']+6*(row['dw']-row['db'])
        if row['category']=='H':
            row['H_type'] = 'original' if ranked['C'].index(b)<ranked['C'].index(g) else 'other'
    row['L_share'] = F(row['cg'],2*n) if n else 'NA'
    row['C_share'] = F(row['cg']+6*row['dg'],2*n+6*row['agree']) if n else 'NA'
    return row,dict(labels=seq,tops=top,scores=score,u_counts=uc,f_counts=fc)
