from common import *
import rebuild,metrics

def validate_swap(rows):
    # Reverse late roles, reflect W, permute X endpoints. Audit-only slot rules are directional.
    other=[]
    for r in reversed(rows):
        y=r.copy()
        for f in ['S','R','N','d','dn','ratio','gap','flip','reverse']:
            y['X1'+f],y['X2'+f]=r['X2'+f],r['X1'+f]
            if f in ('S','R','N','d','dn'):
                y['W'+f]=-int(r['W'+f])
        other.append(y)
        for a,_,_ in EDGES:
            for cut,noend in [(5000,0),(0,0),(5000,1),(10000,0)]:
                d,z,acts=metrics.edge(r,a,cut,noend)
                for u in acts.values():
                    assert 1+z*u==1+(-z)*(-u)
                    assert abs(d)-u*d==abs(-d)-(-u)*(-d)
    for cut,noend in [(5000,0),(0,0),(5000,1),(10000,0)]:
        x=metrics.measure(rows,'all',cut,noend)[0]
        y=metrics.measure(other,'all',cut,noend)[0]
        for k in x:
            if k not in ['W_first','W_last']:
                assert x[k]==y[k]
    assert metrics.interval(rows)[0]==metrics.interval(other)[0]

def run():
    guard('audit')
    order=load('order.bin')
    scores=load('student.bin')
    checks=read(P/'audit.json')['checks']
    alt=scores.copy()
    for i,v in enumerate(scores):
        vec,t=load('vectors/'+str(i)+'.bin')
        assert t==v and math.fsum(vec)==t[0] and round(t[0]/len(vec)*1e6)==t[2]
        assert round(math.fsum(vec[:-1])/(len(vec)-1)*1e6)==t[3]
    for ck in checks:
        i=ck['idx']
        alt[i]=load('audit'+str(i)+'.bin')[1]
    a,b=([s for _,s in sorted(zip(order,x,strict=True))] for x in (scores,alt))
    eligible=list(csv.DictReader((P/'eligibility.csv').open(encoding='utf8')))
    flow=list(csv.DictReader((P/'flow.csv').open(encoding='utf8')))
    k,sel=rebuild.flowcheck(flow,eligible)
    stats=[]
    audit=[]
    for h,((c,q,i),action) in enumerate(zip(sel,read(P/'actions.json'),strict=True)):
        r=dict(qid=q,cell=c,rank=i,**action)
        for name,j,l in EDGES:
            for f,v in [('d',2),('dn',3)]:
                u=3*h+j
                w=3*h+l
                val=r[name+f]=a[w][v]-a[u][v]
                new=b[w][v]-b[u][v]
                if i==1:
                    for threshold in ([5000] if f=='dn' else [0,5000,10000]):
                        def act(d):
                            return sign(d) if abs(d)>threshold else 0
                        audit.append(dict(qid=q,edge=name,mode=f,cut=threshold,delta=new-val,changed=int(act(val)!=act(new))))
        stats.append(r)
    validate_swap(stats)
    out=metrics.compute(stats)
    stage=rebuild.decision(stats[::-1],out)
    for name,values in dict(repeat=stats,audit=audit,**out).items():
        csvout(P/(name+'.csv'),values)
    files=sorted(f.name for f in P.glob('*.csv'))
    for f in files:
        put(R/f,(P/f).read_bytes())
    save(R/'manifest.json',{f:dict(rows=len((R/f).read_bytes().splitlines())-1,sha256=sha(R/f),bytes=(R/f).stat().st_size) for f in files})
    lock('result',files,'audit')
    print('verified',stage,len(stats))
if __name__=='__main__':
    run()
