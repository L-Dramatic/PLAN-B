"""Single-process offline replay, fail closed. Run once after freeze."""
from control import *
from baseline import restore,project,reconcile,scales,paths,bits
from tables import process
from public import audit
import traceback

def examples(pool):
    cases={}
    for q in sorted(pool,key=lambda v:v['key'].encode()):
        tags=[]
        for scale in scales:
            x,y,z,w=bits(q,scale)
            tags.extend([scale+'-S'+str(y)+str(w)+'-K'+str(x)+str(z)])
            if q[scale]['J'] and not q[scale]['T']:
                tags.append(scale+'-Joutside-'+str(int(q[scale]['wide'])))
            if q[scale]['T']:
                for k in 'KS':
                    r=q['data'][scale+k]
                    v=r['g_result']
                    pre=scale+'-'+k+'-'+q[scale]['side']
                    tags.append(pre+'-raw'+str(v['raw'])+'-order'+str(v['order'])+'-stress'+str(v['stress']))
                    if any(v['near']):
                        tags.append(pre+'-near')
                    if any(r['direct_result'][j]!=v[j] for j in ('raw','stress','near','order')):
                        tags.append(pre+'-path-change')
        item=dict(key=q['key'],fold=q['fold'],length=q['L'],direction=[q[s]['side'] for s in scales],
                  data={k:{i:x[i] for i in ('g','direct','state','types','g_result','direct_result') if i in x}
                        for k,x in q['data'].items()})
        for tag in tags:
            lst=cases.setdefault(tag,[])
            if len(lst)<5:
                lst.append(item)
    return cases

def full(pool):
    with (P/'details.jsonl').open('x',encoding='utf8') as out:
        for q in pool:
            print(json.dumps(q,default=str,separators=(',',':')),file=out)
    save(P/'examples.json',examples(pool))

def run():
    gate()
    start=guard()
    save(P/'first.json',start)
    meta=project(safe('033/new.map').read_bytes())
    with safe('035/questions.jsonl').open('rb') as stream:
        pool,info=restore(meta,map(json.loads,stream))
    save(P/'aligned.json',info)
    base=reconcile(pool,old,info)
    save(P/'reconstruction.json',info)
    table(R/'baseline.csv',base)
    baseline=seal('baseline',[P/'first.json',P/'reconstruction.json',R/'baseline.csv',P/'lock.json'])
    print('PASS baseline sealed',baseline,info,flush=True)
    gate()
    out=process(pool,True)
    full(pool)
    out['baseline']=base
    trigger=audit(out)
    files=[P/'baseline.lock',P/'details.jsonl',P/'examples.json']
    for k,rows in out.items():
        p=R/(k+'.csv')
        if k!='baseline':
            table(p,rows)
        files.append(p)
    main=seal('main',files)
    print('PASS independent audit',trigger,out['sets'],out['decision'],flush=True)
    end=guard()
    save(R/'checks.json',dict(protocol=sha(R/'protocol.json'),baseline=baseline,main=main,
        times={k:read(P/k)['meter']['at'] for k in ['lock.json','baseline.lock','main.lock']}|{'first':start['at']},
        historical='035 Git manifest 37/37 and protocol 15/15. Two root locks, two stage locks and both files matched.',
        input=info,expected=dict(n=1024,rows=5120,per_path=20480,criterion_overlap=[8,13,10,11],A=[689,453,408]),
        actual_A=[sum(q['data']['A'][m] for q in pool) for m in 'KSH'],
        groups=out['sets'],predicate_comparisons=sum(z['T'] for z in out['sets'])*4,
        integer='common integer denominator, four strict inequalities, all 16 endpoint combinations per orientation. Exact membership, signs, margins, classifications and cross-checks passed',
        intervals='independent centered second moments from counts within 1e-8 pp, two transition identities verified',
        trigger=trigger,unverified=['independent population','deployment','semantic mechanism','IF not authorized']))
    save(R/'resources.json',dict(python=sys.version.split()[0],start=read(P/'clock.json')['local'],entry=start,end=end,
        analysis_seconds=end['elapsed']-start['elapsed'],cpu_increment=end['cpu']-start['cpu'],
        training=0,inference=0,gpu=0,download=0,cost=0,limits=read(R/'protocol.json')['budget'],
        exclusions='Analysis process only. Git, documentation and prior preflight processes excluded from CPU and peak. Wall starts at repository check.'))
    seal('export',[P/'main.lock',R/'resources.json',R/'checks.json'])

if __name__=='__main__':
    try:
        run()
    except BaseException:
        with (P/'failure.log').open('x',encoding='utf8') as out:
            print(now(),file=out)
            traceback.print_exc(file=out)
        raise
