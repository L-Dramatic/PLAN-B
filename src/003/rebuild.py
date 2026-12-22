"""Public-only reconstruction and validation from repeat.csv and pool.csv."""
from pathlib import Path
from collections import defaultdict, Counter
from fractions import Fraction as Q
import csv
import io

ROOT = Path('reports/003')
PAIRS = [('C','E'),('C','RND'),('C','L'),('E','L')]
METHODS = ('L','C','E','RND')
CASES = ('G','H','wrong_diff','unchanged')


def demand(condition):
    if not condition:
        raise ValueError('public invariant')


def sign(v):
    return int(v>0)-int(v<0)


def encode(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode('utf8')


def load(path):
    with path.open(encoding='utf8') as f:
        for row in csv.DictReader(f):
            yield {k:(v if k in ['qid','category','case','H_type'] or v=='NA' else
                      Q(v) if '/' in v else int(v)) for k,v in row.items()}


def validate(r):
    n = r['groups']
    demand(r['cost']==r['parent_cost']+r['regen_cost']<=250000 and
           r['repeated']==(n>r['unique_slots']) and 0<=r['agree']<=n and
           r['empty']==(n==0) and r['absent']==(r['cg']==0))
    for m in METHODS:
        for t in 'UF':
            v = r[m+'_'+t]
            demand(0<=v<=1 and (not r['absent'] or v==0))
        if m!='RND':
            top = r[m+'_top']
            demand(r[m+'_U']==Q(r[m+'_in'],top or 1) and r[m+'_F']<=r[m+'_in'] and
                   (top>1 or r[m+'_F']==r[m+'_U']))
    demand(r['both_unique']==(r['L_top']==r['C_top']==1))
    kind = ('G' if r['C_F']>r['L_F'] else 'H' if r['C_F']<r['L_F']
            else 'wrong_diff' if r['LC_change'] else 'unchanged')
    demand(kind==r['category'] and (kind=='H')==(r['H_type'] in ['other','original']))
    if r['absent'] or r['no_wrong']:
        demand(all(r[k]=='NA' for k in ('ML','MC','cb','cw','dw','db','J','same_rival')))
    else:
        b = r['cb']+6*r['db']
        w = r['cw']+6*r['dw']
        demand(r['J']==w-b>=0 and r['ML']==r['cg']-r['cb'] and
               r['MC']==r['cg']+6*r['dg']-w==r['ML']+6*(r['dg']-r['db'])-r['J'])
        for m in 'LC':
            v = r['M'+m]
            demand(r[m+'_in']==(v>=0) and (v<0 or (v==0)==(r[m+'_top']>1)))
        if kind=='G':
            demand(r['dg']>r['db'])
        if kind=='H':
            demand(r['dw']>r['dg'] and
                   (r['cg']+6*r['dg']==b or (r['H_type']=='other')==(r['cg']+6*r['dg']>b)))
    if n:
        demand(r['L_share']==Q(r['cg'],2*n) and
               r['C_share']==Q(r['cg']+6*r['dg'],2*n+6*r['agree']))


def stats(rows):
    n = len(rows)
    d = dict(trials=n)
    for k in ['groups','unique_slots','repeated','agree','parent_cost','regen_cost','cost','empty',
              'absent','no_wrong','both_unique','LC_change','CE_change','LE_change',
              'LC_set_change','CE_set_change','LE_set_change']:
        d[k] = sum(r[k] for r in rows)
    d['extra_slots'] = d['groups']-d['unique_slots']
    d['zero_dg'] = sum(not r['dg'] for r in rows)
    d['present_zero_dg'] = d['zero_dg']-d['absent']
    d['comparable'] = sum(r['same_rival']!='NA' for r in rows)
    d['rival_changed'] = sum(r['same_rival']==0 for r in rows)
    d['both_tie'] = sum(r['L_top']>1 and r['C_top']>1 for r in rows)
    for m in 'LCE':
        d[m+'_ties'] = sum(r[m+'_top']>1 for r in rows)
        d[m+'_gold_ties'] = sum(r[m+'_top']>1 and r[m+'_in'] for r in rows)
    for k in CASES:
        d[k] = sum(r['category']==k for r in rows)
    for h in ['original','other']:
        d['H_'+h] = sum(r['H_type']==h for r in rows)
    demand(d['H']==d['H_original']+d['H_other'])
    for m in METHODS:
        for t in 'UF':
            k = m+'_'+t
            total = sum((r[k] for r in rows),Q())
            d[k+'_sum'] = total
            d[k+'_mean'] = float(total/n) if n else 'NA'
    for m in 'LC':
        shares = [r[m+'_share'] for r in rows if r['groups']]
        d[m+'_mean_share'] = float(sum(shares,Q())/len(shares)) if shares else 'NA'
        num = sum(r['cg']+(6*r['dg'] if m=='C' else 0) for r in rows)
        den = 2*d['groups']+(6*d['agree'] if m=='C' else 0)
        d[m+'_num'],d[m+'_den'] = num,den
        d[m+'_combined_share'] = float(Q(num,den)) if den else 'NA'
    for t in 'UF':
        for a,b in PAIRS:
            d[t+'_'+a+'_'+b+'_pp'] = float(100*(d[a+'_'+t+'_sum']-d[b+'_'+t+'_sum'])/n) if n else 'NA'
    return d


def contrast(q,rows,t,a,b):
    x = [r[a+'_'+t] for r in rows]
    y = [r[b+'_'+t] for r in rows]
    diff = [l-r for l,r in zip(x,y,strict=True)]
    n = len(x)
    total = sum(diff,Q())
    pos = sum((v for v in diff if v>0),Q())
    return dict(qid=q,rule=t,pair=a+'-'+b,n=n,left=sum(x,Q()),right=sum(y,Q()),
                left_mean=float(sum(x,Q())/n),right_mean=float(sum(y,Q())/n),
                increased=sum(v>0 for v in diff),decreased=sum(v<0 for v in diff),
                positive=pos,negative=total-pos,net=total,exact_pp=100*total/n,
                pp=float(100*total/n),direction=sign(total))


def build(root=ROOT):
    pool = {r['qid']:r for r in load(root/'pool.csv')}
    by = defaultdict(list)
    all_rows = list(load(root/'repeat.csv'))
    for r in all_rows:
        validate(r)
        by[r['qid']].append(r)
    demand(len(by)==30 and set(by)==set(pool) and sum(r['n'] for r in pool.values())==3838)
    diag,strata,contrasts,summary,loo = [],[],[],[],[]
    for q,rows in sorted(by.items()):
        demand(sorted(r['trial'] for r in rows)==list(range(1,501)))
        p = pool[q]
        demand(p['L']==Q(p['cg'],2*p['n']) and p['C']==Q(p['cg']+6*p['dg'],2*p['n']+6*p['agree']))
        diag.append(dict(qid=q,**stats(rows),**{'pool_'+k:v for k,v in p.items() if k!='qid'}))
    for q,rows in [('ALL',all_rows),*sorted(by.items())]:
        for key,values in [('category',CASES),('repeated',[0,1]),('both_unique',[0,1]),('all',['all'])]:
            for v in values:
                subset = [r for r in rows if key=='all' or r[key]==v]
                strata.append(dict(qid=q,split=key,value=v,**stats(subset)))
    for t in 'UF':
        for a,b in PAIRS:
            per = [contrast(q,rows,t,a,b) for q,rows in sorted(by.items())]
            contrasts.extend(per)
            s = contrast('ALL',all_rows,t,a,b)
            total = sum(r['exact_pp'] for r in per)
            demand(total/30==s['exact_pp'])
            drop = []
            for r in per:
                value = (total-r['exact_pp'])/29
                drop.append(dict(excluded=r['qid'],rule=t,pair=s['pair'],questions=29,
                                 exact_pp=value,pp=float(value),direction=sign(value),
                                 sign_changed=int(sign(value)!=s['direction']),reversed=int(value*total<0)))
            loo.extend(drop)
            lo,hi = min(r['exact_pp'] for r in drop),max(r['exact_pp'] for r in drop)
            s.update(min_pp=float(lo),max_pp=float(hi),min_exact=lo,max_exact=hi,
                     sign_changed=sum(r['sign_changed'] for r in drop),
                     reversed=sum(r['reversed'] for r in drop),zeros=sum(not r['direction'] for r in drop),
                     stable_positive=int(total>0 and lo>0),stable_negative=int(total<0 and hi<0))
            summary.append(s)
    flip = any(a['direction']*b['direction']<0 for a,b in zip(summary[:4],summary[4:]))
    verdict = ('当前条件未显示真实配对优于边际对照' if summary[0]['direction']<=0 else
               '值得独立题集确认' if all(r['stable_positive'] for r in summary[:3]) else '增量依赖题目或对照')
    for s in summary:
        s.update(F_reversal=int(flip),decision=verdict)
    return dict(diagnostics=diag,strata=strata,contrasts=contrasts,summary=summary,leave_one_out=loo)


if __name__=='__main__':
    for name,rows in build().items():
        demand(encode(rows)==(ROOT/(name+'.csv')).read_bytes().replace(b'\r\n',b'\n'))
        print(name,len(rows),'OK')
