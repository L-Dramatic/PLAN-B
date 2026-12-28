"""Aggregate diagnostics. Keep all linkable records in the private run directory."""
from common import *
from metrics import *
import audit
from itertools import combinations,product
from statistics import fmean

def export(name,rows):
    csvout(P/(name+'.csv'),rows)

def old_table(rows):
    s=describe(rows,'A')
    assert [s[k] for k in 'HWXF']==[425,503,23,73]
    assert (s['K_both'],s['S_both'])==(694,472)
    assert [s['K'+d+'_ok']+s['S'+d+'_ok'] for d in 'xy']==[1743,1468]
    assert s['mean']*4096==3211 and not s['K_tie']+s['S_tie']
    cells=Counter((x['K']=='both',x['S']=='both') for x in rows)
    assert [cells[k] for k in product([True,False],repeat=2)]==[425,269,47,283]
    w=[x for x in rows if x['state']=='W']
    for key in 'ab':
        s['W_'+key]=sum(x['K']==x['S']==key for x in w)
    s['W_K']=sum(x['K']=='both' for x in w)
    s['W_S']=sum(x['S']=='both' for x in w)
    s['W_errors']=sum(x['codes'].count(0) for x in w)
    s['same_errors']=sum(x[k] in ('a','b') for x in rows for k in 'KS')
    assert 187<=s['W_a']+s['W_b']<=283 and 220<=s['W_K']+s['W_S']<=316
    assert 690<=s['W_errors']<=786 and s['same_errors']==879
    export('old032',[s])
    labels=['both','a','b','reverse','tie']
    export('old_cross',[dict(K=k,S=j,n=sum(x['K']==k and x['S']==j for x in rows)) for k,j in product(labels,repeat=2)])

def transitions(allrows,second):
    tab=[]
    wtab=[]
    for head,rows in allrows.items():
        a=allrows['A']
        cells=Counter((x['state'],y['state']) for x,y in zip(a,rows))
        check=Counter()
        for i in reversed(range(len(rows))):
            check[second['A'][i]['state'],second[head][i]['state']]+=1
        assert cells==check
        assert sum(y['H']-x['H'] for x,y in zip(a,rows))==sum(cells[k,'H']-cells['H',k] for k in 'WXF')
        for before,after in product('HWXF',repeat=2):
            tab.append(dict(head=head,before=before,after=after,n=cells[before,after]))
        if head not in 'PB':
            continue
        def sub(x):
            if x['state']!='W':
                return x['state']
            if x['K']==x['S'] and x['K'] in ('a','b'):
                return 'W_'+x['K']
            return 'W_K' if x['K']=='both' else 'W_S' if x['S']=='both' else 'W_rest'
        for name in ['W_a','W_b','W_K','W_S','W_rest','H','X','F']:
            sel=[(x,y) for x,y in zip(a,rows) if sub(x)==name]
            flips=[(i,j) for x,y in sel for i,j in zip(x['codes'],y['codes'])]
            wtab.append(dict(head=head,base=name,n=len(sel),to_H=sum(y['H'] for x,y in sel),
                lost_H=sum(x['H'] and not y['H'] for x,y in sel),lost_correct=sum(i==2 and j<2 for i,j in flips),
                gained_correct=sum(i<2 and j==2 for i,j in flips),correct_to_error=sum(i==2 and j==0 for i,j in flips)))
        assert sum(x['n'] for x in wtab if x['head']==head)==1024
    export('transitions',tab)
    export('subgroups',wtab)

def decomposition(rows):
    parts=[]
    for head,z in rows.items():
        for j,key in enumerate('KS'):
            pairs=[r['g'][2*j:2*j+2] for r in z]
            common=[abs(x+y)/2 for x,y in pairs]
            reaction=[(x-y)/2 for x,y in pairs]
            ratio=[c/(c+abs(t)) for c,t in zip(common,reaction) if c or t]
            ok=sum(t>c for t,c in zip(reaction,common))
            assert ok==sum(r[key]=='both' for r in z)
            parts.append(dict(head=head,view=key,n=len(z),abs_C=fmean(common),Tg=fmean(reaction),
                 abs_Tg=fmean(map(abs,reaction)),positive=fmean(t>0 for t in reaction),
                 ratio=fmean(ratio) if ratio else '',zero=len(z)-len(ratio),
                 abs_g=fmean(abs(g) for pair in pairs for g in pair),both=ok))
    export('components',parts)
    ways=[]
    for change in [1,-1]:
        ct=Counter()
        for x,y in zip(rows['A'],rows['P']):
            if metric(y,'S')-metric(x,'S')==change:
                a,b=x['g'][2:]
                c,d=y['g'][2:]
                ct[abs(c+d)<abs(a+b),c-d>a-b]+=1
        ways.append(dict(change=change,n=sum(ct.values()),C_only=ct[True,False],T_only=ct[False,True],
                         both=ct[True,True],neither=ct[False,False]))
    export('mechanism',ways)

def lengths(rows,lens):
    strata=dict(short=lambda a,b:a<b,equal=lambda a,b:a==b,long=lambda a,b:a>b,near=lambda a,b:10*abs(a-b)<=max(a,b))
    tab=[]
    for name,fn in strata.items():
        for head in 'APBT':
            sel=[r for i,r in enumerate(rows[head]) if fn(*lens[i*8:i*8+2])]
            rec=dict(stratum=name,head=head,n=len(sel))
            for k in ('Sx','Sy','S','H'):
                vals=[F(r['codes'][2+int(k=='Sy')],2) if len(k)>1 else metric(r,k) for r in sel]
                rec[k+'_sum']=str(sum(vals))
                rec[k]=float(sum(vals)/len(vals)) if vals else ''
            tab.append(rec)
    export('lengths',tab)
    joint=[]
    for h,j in combinations('APBT',2):
        count=Counter((metric(x,'S'),metric(y,'S')) for x,y in zip(rows[h],rows[j]))
        joint.append(dict(left=h,right=j,both=count[1,1],left_only=count[1,0],right_only=count[0,1],neither=count[0,0]))
    export('joint',joint)

def paired(rows,second):
    main,desc=[],[]
    ref,other={},{}
    for key,c,z in [('S',k,2.64) for k in 'ABTYZL']+[(k,'A',1.96) for k in ['K','S','H','mean']]:
        a,b=[[metric(q,key) for q in rows[h]] for h in ('P',c)]
        rec=moments(a,b,z)
        x,y=[[audit.value(q,key) for q in second[h]] for h in ('P',c)]
        delta,se=audit.check(rec,x,y,z)
        if z==2.64:
            rec.update(control=c,both=sum(i*j for i,j in zip(a,b)),neither=sum(not(i or j) for i,j in zip(a,b)))
            assert Counter(zip(x,y))==Counter(zip(a,b))
            main.append(rec)
            ref[c]=(delta,se)
        else:
            desc.append(dict(metric=key,**rec))
            other[key]=delta
    export('paired',main)
    export('warnings',desc)
    return main,desc,ref,other
