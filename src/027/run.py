"""Separate one-time freeze and replay commands. Run with python -B from repository root."""
import concurrent.futures, subprocess, traceback
from base import *
import analyse as a
import independent as b
import markers as m

def freeze():
    import numpy,tokenizers
    tests=subprocess.check_output([sys.executable,'-B','tests/027/synthetic.py','--local']).decode().strip()
    assert tests.endswith('PASS')
    dump(R/'inputs.json',verify())
    proto=dict(at=now(),base='a7a34475f552afe6a868bc0f3b5b3f11e1a9b6d7',
               prior='2910e1447d1184b177a50aedb858b3094cd1f882',task='TASK.md v1.0 sections 1-8 binding',
               prior_manifest=sha(Path('reports/026/manifest.json').read_bytes()),
               prior_inputs=sha(Path('reports/026/inputs.json').read_bytes()),
               inputs=sha((R/'inputs.json').read_bytes()),frozen=snapshot(),synthetic=tests,
               python=sys.version.split()[0],numpy=numpy.__version__,tokenizers=tokenizers.__version__,
               hypothesis='Does teacher ranking increase all-box removal in the clean negative pool?',
               seed=None,order='numeric step then line from 1; question_key or input UTF-8 ascending. Physical rows. '
               'First non-null finite teacher mean descending then step,line ascending. Fixed top positive.',
               N=N,selection='C excludes response_length == 3072 or standalone last 256 with <=124 distinct 8-grams. '
               'T_C vs exact U_C. Empty uses original first for both. Singletons kept.',
               markers='TASK section 4. Conditional EOS. R = J[len(P):]. Main prefix 2048. V excludes prompt. '
               'Drop one trailing EOS per segment. Escaped balanced nonempty boxed. Last by position. '
               'parsed_answer trimmed string vs last raw trimmed interior only. No regrading.',
               metric='Y=B*(1-Vb). d=teacher Y - pool fraction. delta=100 sum(d)/N. '
               'SE=100 sqrt((sum(d^2)-sum(d)^2/N)/(N*(N-1))). 1.96 sensitivity interval.',
               diagnostics='Section 6 all. Negative prefix mismatch in C or fallback zeroes gap. '
               '1024 excludes p>=1024. Boxed subpool of C, empty gives zero. Short means standalone <256. '
               'Switch diagnostics on changed questions only. Inverse empirical CDF p25/50/75/90.',
               stop=['execution or checks fail','upper <2 then delta <2 pp','lower or match or boxed <=0',
                     '100 J0/N <1','input signal only'],check='full dual parsing and batch vs single, '
               'candidate weights and two-pass variance, 1e-8 pp. No threshold changes.',
               budget=dict(cpu=4,threads=1,memory_GiB=8,new_GiB=2,seconds=10800,reserve=900,expense=0,network='project Git only'),
               release='Original implementation and reviewed aggregates only. No held-out, model or student data.')
    dump(R/'protocol.json',proto)
    digest=sha((R/'protocol.json').read_bytes())
    dump(P/'lock.json',dict(sha256=digest,at=now(),anchor=ANCHOR))
    lock()
    print(tests,proto['at'],digest,flush=True)

def index(files):
    groups,keys,inverse,pools={},{},{},{}
    for step,file in enumerate(files,1):
        raw=lines(step,file)
        for i,line in enumerate(raw,1):
            x=json.loads(line)
            key,label,s=m.parse(x)
            prompt=x['input']
            assert keys.setdefault(key,prompt)==prompt and inverse.setdefault(prompt,key)==key
            key=inverse[prompt]
            assert int(x['step'])==step and type(x['uid']) in (str,int)
            assert groups.setdefault((step,x['uid']),key)==key
            pools.setdefault(key,[[],[]])[label].append((s,step,i))
        log('access.jsonl',phase='index',step=step,rows=len(raw),verified=True)
    totals=[sum(len(pair[k]) for pair in pools.values()) for k in [1,0]]
    mixed=sorted((k for k,pair in pools.items() if all(pair)),key=str.encode)
    assert [len(groups),len(keys),*totals,len(mixed)]==[14976,11916,139923,99669,N]
    order=collections.defaultdict(dict)
    for q,k in enumerate(mixed):
        for label,pool in enumerate(pools[k]):
            for rank,(s,step,i) in enumerate(sorted(pool,key=lambda t:(-t[0],t[1],t[2])),1):
                order[step][i]=(q,label,s,rank)
    assert sum(map(len,order.values()))==210906
    return mixed,order

def historic(rows,keys):
    qs=OLD/'questions.jsonl'
    f=OLD/'rows.csv'
    assert qs.resolve()==ROOT/qs and f.resolve()==ROOT/f
    if qs.exists():
        with qs.open(encoding='utf8') as src:
            for q,(k,line) in enumerate(zip(keys,src,strict=True)):
                old=json.loads(line)
                assert (old['q'],old['key'],old['praw'])==(q,k,rows[q][0]['p'])
    if f.exists():
        with f.open(encoding='utf8',newline='') as src:
            sequence=(x for group in rows for x in sorted(group,key=lambda z:(-z['label'],z['rank'])))
            for x,y in zip(sequence,csv.DictReader(src),strict=True):
                for k in ['q','step','line','rank','uid','c']:
                    assert str(x[k])==y[k]
                assert float(y['score'])==x['score'] and y['side']==('pos' if x['label'] else 'neg')
                assert y['s2048']==a.state(x,2048) and y['s4096']==a.state(x,4096)
    return dict(questions=qs.exists(),rows=f.exists())

def run():
    lock()
    os.environ['MAIN27']=str(os.getpid())
    files=verify()['files']
    first=now()
    dump(P/'first.json',dict(at=first))
    keys,order=index(files)
    print('index verified',len(keys),first,peak(),flush=True)
    jobs=[(i,f,order[i]) for i,f in enumerate(files,1)]
    workers={}
    with concurrent.futures.ProcessPoolExecutor(3,initializer=m.init) as ex:
        for z in ex.map(m.work,jobs):
            workers[z['pid']]=z
            log('access.jsonl',phase='tokenize',**z)
            budget()
            if z['step']%12==0 or z['step']==234:
                print('shards',z['step'],'seconds',round(elapsed()),'peak sum',peak()+sum(w['peak'] for w in workers.values()),flush=True)
    rows=[[] for _ in keys]
    for i in range(1,235):
        with (P/f'part-{i}.jsonl').open(encoding='utf8') as f:
            for line in f:
                x=json.loads(line)
                assert x['step']==i and order[i].pop(x['line'])==(x['q'],x['label'],x['score'],x['rank'])
                rows[x['q']].append(x)
        assert not order[i]
        budget()
    historic_checks=historic(rows,keys)
    records=[]
    cross=[]
    counts=collections.Counter()
    with (P/'questions.jsonl').open('x',encoding='utf8') as out:
        for q,group in enumerate(rows):
            v,arms,detail=a.question(q,group)
            check=b.check_question(group,v,arms,detail)
            cross.append(check)
            records.append((v,arms,detail))
            print(json.dumps(dict(key=keys[q],summary=v,arms=arms,detail=detail,independent=check),
                             default=str,ensure_ascii=False),file=out)
            for x in group:
                counts.update({k:x[k] for k in ('mismatch','existing','changed','parsed_present','parsed','match','O','B')})
                counts.update({w+'_'+k:x[w][k] for w in ['main','small'] for k in ['partial','Y','last','eos_only']})
            if q%500==0:
                budget()
    main,decision,diag=a.summarize(records)
    independent=b.verify_totals(cross,main,decision)
    dump(P/'all_counts.json',counts)
    for name,data in [('summary',[main]),('decision',[decision]),('diagnostics',diag)]:
        csvwrite(P/(name+'.csv'),data)
    lock()
    size=sum(f.stat().st_size for f in P.rglob('*') if f.is_file())
    assert size<1700*1024**2
    result=dict(first_read=first,finished=now(),seconds=elapsed(),peak_sum=peak()+sum(w['peak'] for w in workers.values()),
                cpu_seconds=time.process_time()+sum(w['cpu'] for w in workers.values()),disk=size,
                historical=historic_checks,independent=independent,synthetic=get(R/'protocol.json')['synthetic'])
    dump(P/'result.json',result)
    print(main,decision,result,flush=True)

if __name__=='__main__':
    try:
        {'freeze':freeze,'run':run}[sys.argv[1]]()
    except Exception:
        log('failures.jsonl',trace=traceback.format_exc(),seconds=elapsed())
        raise
