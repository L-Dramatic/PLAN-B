"""Only pre-specified contrasts and history checks. No scoring or selection API."""
from statistics34 import *
from common import *
from design import name
import second

def history(old):
    tags=['both','K','S','none']
    status={k:[state(x=='both',y=='both') for x,y,c in rows] for k,rows in old.items()}
    for k,v in dict(A=[408,281,45,290],P=[561,288,32,143],B=[566,291,32,135]).items():
        assert [status[k].count(z) for z in tags]==v
    tab=[]
    for head in 'PBTY':
        cells=Counter(zip(status['A'],status[head],strict=True))
        if head=='P':
            assert cells['K','both']>=107 and cells['both','K']>=42
            assert sum(cells[q,'K'] for q in tags if q!='K')>=138
        for i,j in product(tags,repeat=2):
            tab.append(dict(head=head,before=i,after=j,n=cells[i,j]))
    csvout(P/'old_flow.csv',tab)
    counts=Counter(tuple(int(old[h][i][1]=='both') for h in 'PBT') for i in range(1024))
    assert [counts[0,0,0]+counts[1,1,1],counts[1,0,0]+counts[0,1,1],
            counts[0,1,0]+counts[1,0,1],counts[0,0,1]+counts[1,1,0]]==[904,113,2,5]
    csvout(P/'old_joint.csv',[dict(P=i,B=j,T=k,n=counts[i,j,k]) for i,j,k in product(range(2),repeat=3)])

def groups(data):
    def types(key):
        return [state(x,y) for x,y in zip(data[key]['K'],data[key]['S'])]
    base=types('A')
    rows=[]
    for label in ['both','K','S','none','all']:
        ids=[j for j,v in enumerate(base) if v==label or label=='all']
        row=dict(base=label,n=len(ids))
        for arm in 'DU':
            keys=[name(b,h,arm,'B') for b,h in product(range(16),range(2))]
            for metric in ['S','H']:
                row[arm+'_'+metric]=F(sum(data[k][metric][j] for j in ids for k in keys),32*len(ids))
            new=[types(k) for k in keys]
            row[arm+'_enter']=F(sum(base[j]!='K' and v[j]=='K' for j in ids for v in new),32)
            row[arm+'_leave']=F(sum(base[j]=='K' and v[j]!='K' for j in ids for v in new),32)
        for met in ['S','H']:
            row[met+'_pp']=float(100*(row['D_'+met]-row['U_'+met]))
        rows.append(row)
    csvout(P/'diagnostics.csv',rows)

def aggregate(data,alt,counts,keys,links):
    lookup={x['model']:x for x in counts}
    detail={}
    reps=[]
    hist=[]
    records=[]
    out={}
    independent={}
    groups(data)
    hashes=[x['key'] for x in keys]
    for head in 'BT':
        for b,h in product(range(16),range(2)):
            d,u=[name(b,h,k,head) for k in 'DU']
            left,right=data[d]['S'],data[u]['S']
            rect=cells(left,right)
            assert sum(rect.values())==1024
            check=Counter(2*x+y for x,y in zip(alt[d]['S'],alt[u]['S']))
            assert [rect[k] for k in ['neither','U_only','D_only','both']]==[check[i] for i in range(4)]
            rec=dict(head=head,b=b,half=h,**rect)
            for k,tag in zip('DU',(d,u)):
                rec.update({k+'_'+a:v for a,v in lookup[tag].items() if a!='n'})
                rec[k+'_IF']=sum(data[tag]['IF'])/160
            rec['n']=1024
            reps.append(rec)
            log(P/'cases.jsonl',head=head,b=b,half=h,
                D_only=[hashes[j] for j in range(1024) if left[j]>right[j]],
                U_only=[hashes[j] for j in range(1024) if left[j]<right[j]])
    csvout(P/'repeat.csv',reps)
    for head,pair,key in contrasts():
        unit=8 if key=='mean' else 1
        def extract(dataset,arm):
            return [dataset['A' if arm=='A' else name(b,h,arm,head)][key] for b,h in product(range(16),range(2))]
        x,y=[extract(data,arm) for arm in pair]
        rec,q,r=moments(x,y,unit)
        a,c=[extract(alt,arm) for arm in pair]
        independent[head,pair,key]=second.check(a,c,unit,rec,q,r)
        out[head,pair,key]=dict(head=head,contrast=pair,metric=key,**rec)
        detail['-'.join([head,pair,key])]=dict(q=q,r=r,keys=hashes if key!='IF' else [item[0] for item in links])
        for b,v in enumerate(r):
            records.append(dict(head=head,contrast=pair,metric=key,b=b,r=v,pp=float(v*100)))
        if key=='S':
            bucket=Counter(v*32 for v in q)
            assert all(v.denominator==1 and abs(v)<=32 for v in bucket)
            hist.extend(dict(head=head,twice_R_q=i,n=bucket[i]) for i in range(-32,33))
    write(P/'details.json',detail)
    csvout(P/'moments.csv',list(out.values()))
    csvout(P/'summary.csv',[{k:v for k,v in rec.items() if not k.endswith(('_sum','_sq','_total'))} for rec in out.values()])
    csvout(P/'differences.csv',records)
    csvout(P/'frequency.csv',hist)
    decision=judge(out)
    assert second.decision(independent)==decision['trigger']
    csvout(P/'decision.csv',[decision])
    print(decision)
