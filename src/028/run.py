"""Freeze -> official anchors -> two blind locks -> paired post-lock scoring."""
import sys,time,ctypes,os,datetime,random,csv,subprocess,traceback,json
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal as D
from acquire import P,R,FILES,sha
import align,choose,measure

START=1353279.5394733
TASK='c9981cc6e99c7a07c13dbe26a26b9acefb12ceb418e61da489b5d14589a76df8'
assert __debug__ and sys.dont_write_bytecode
def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.sendto'):
        raise PermissionError
sys.addaudithook(offline)

def now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()

def budget():
    class Mem(ctypes.Structure):
        _fields_=[('cb',ctypes.c_uint32),('fault',ctypes.c_uint32)]+[(str(i),ctypes.c_size_t) for i in range(8)]
    m=Mem()
    m.cb=ctypes.sizeof(m)
    h=ctypes.c_void_p(-1)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(h,ctypes.byref(m),m.cb)
    mask=ctypes.c_size_t()
    assert ctypes.windll.kernel32.GetProcessAffinityMask(h,ctypes.byref(mask),ctypes.byref(ctypes.c_size_t()))
    assert mask.value.bit_count()<=4 and getattr(m,'0')<7*1024**3
    assert 0<=time.monotonic()-START<9900
    assert all(os.environ[k]=='1' for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'])
    return getattr(m,'0')

def write(f,x):
    with f.open('xb') as out:
        out.write((json.dumps(x,default=str,ensure_ascii=False,indent=2)+'\n').encode())

def read(f):
    return json.loads(f.read_bytes())

def snapshot():
    assert sha((R/'TASK.md').read_bytes())==TASK
    return {f.as_posix():sha(f.read_bytes()) for f in [R/'TASK.md',R/'inputs.json',
            *sorted(Path('src/028').rglob('*.py')),*sorted(Path('tests/028').rglob('*.py'))]}

def freeze():
    import numpy
    budget()
    check=subprocess.check_output([sys.executable,'-B','tests/028/synthetic.py']).decode().strip()
    assert check.endswith('PASS')
    config=dict(at=now(),base='baafae0bf2d3a056ff5952d9a739eb070a635150',synthetic=check,
                previous_lock='8397aac65c65e16493d539a016a444db306638cec9804f3e41c50d1788e8b700',
                compatibility='Initial exact alignment failed before ensemble selection. Text-only diagnosis. '
                'Remove uniform empty reasoning wrapper in Q, terminal marker pair in W. Validate repeated '
                'export indices, use full partition, prompt and ordered reply content. No score-based matching.',
                python=sys.version.split()[0],numpy=numpy.__version__,frozen=snapshot(),
                task='TASK.md v1.0 sections 1-6 binding, all criteria fixed',
                question='Does removing dominated answers from the normalization reference only improve mean target credit?',
                order='Five partitions N=1763. Align exact role contents and ID per TASK. L order except Ties. '
                'Verify official 15 sums and per-row results before blind selection. No Ties labels or scores evaluated.',
                seed=28028,shuffle='one Python Random stream, new [0,1,2,3] per question. Same order across columns. '
                'Separate blind verification uses all rows in reversed order, no RNG. Both sets locked before scoring.',
                numeric='Decimal 72 and 100 digits. Exact raw sums, dominance and credit. Max deficit <=1e-24 ties. '
                'Dominance by one rival, >= all and > some. Both choose only undominated items. '
                'Column-centered sample sd plus 0.0001 on A vs F. Borda midrank. Global unlabeled 7052 rows.',
                diagnostic='Per question any changed winner set from omitting one dominated reference, max absolute '
                'target credit change, max symmetric difference. epsilon=0 and LQ only. No other variants.',
                metric='F minus A, equal question. U=sum positive and H_minus=sum negative magnitudes, each times 100/N. '
                'SE=100/N sqrt(G/(G-1) sum (D_g-n_g mean)^2). Group by identical user prompts across partitions. '
                'CI +/-1.96 SE, include question-level paired alternative. Exact totals. Tolerance 1e-8 pp.',
                stop=['execution or invariant failure','U<1','delta<1 or low<=0',
                      'positive partitions<3 or no strict lead over all six','review only'],
                budget=dict(logical=4,threads=1,seconds=10800,reserve=900,ram_GiB=8,disk_GiB=2,external_MiB=128,
                            attempts_per_file=2,cost=0),release='Only original code, task, synthetic tests and non-reconstructive aggregates.')
    write(R/'protocol.json',config)
    write(P/'lock.json',dict(at=now(),digest=sha((R/'protocol.json').read_bytes())))
    print(check,config['at'],read(P/'lock.json'),flush=True)

def lock():
    budget()
    assert read(P/'lock.json')['digest']==sha((R/'protocol.json').read_bytes())
    assert read(R/'protocol.json')['frozen']==snapshot()
    source=read(R/'inputs.json')
    assert source['body_bytes']<=128*1024**2
    for k,(_,digest) in FILES.items():
        f=P/(k+'.json')
        assert f.resolve()==Path.cwd()/f and sha(f.read_bytes())==digest
        assert len(source['files'][k]['attempts'])<=2

def map_back(pred,order):
    def transform(win):
        return tuple(sorted(order[i] for i in win))
    wins={}
    for k,win in pred['w'].items():
        key='omit'+str(order[int(k[-1])]) if k.startswith('omit') else k
        wins[key]=transform(win)
    return transform(pred['front']),wins

def csvfile(name,items):
    with (P/name).open('x',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,list(items[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(items)

def run():
    lock()
    write(P/'first.json',dict(at=now()))
    pairs,mats,meta=align.load()
    again,other,checks=align.load(True)
    assert pairs==again and meta==checks and mats==other
    write(P/'anchors.json',dict(at=now(),**meta))
    print('alignment and 15 anchors PASS',meta,flush=True)
    den,den2=choose.global_sd(mats),choose.backup_sd(other)
    assert all(abs(x-y)<D('1e-50') for x,y in zip(den,den2))
    rng=random.Random(28028)
    with (P/'mapping.jsonl').open('x',encoding='utf8') as mapping, (P/'blind.jsonl').open('x') as blind:
        for i,m in enumerate(mats):
            order=list(range(4))
            rng.shuffle(order)
            group=pairs[i]
            print(json.dumps(dict(order=order,inverse=[order.index(t) for t in range(4)],
                                  aligned=group,matrix=m,target=0),default=str,ensure_ascii=False),file=mapping)
            print(json.dumps([m[k] for k in order],default=str),file=blind)
    lock()
    with (P/'blind.jsonl').open() as src,(P/'primary.jsonl').open('x') as dst:
        for i,line in enumerate(src):
            x=tuple(tuple(map(D,row)) for row in json.loads(line))
            out=choose.primary(x,den)
            print(json.dumps(out,default=str),file=dst)
            if i%250==0:
                print('blind checked',i+1,'peak',budget(),flush=True)
    with (P/'secondary.jsonl').open('x') as dst:
        for x in other:
            print(json.dumps(choose.other(tuple(reversed(x)),den2)),file=dst)
    files=['primary.jsonl','secondary.jsonl','mapping.jsonl','blind.jsonl','anchors.json']
    write(P/'winner-lock.json',dict(at=now(),scales=[den,den2],files={k:sha((P/k).read_bytes()) for k in files}))
    for k,digest in read(P/'winner-lock.json')['files'].items():
        assert sha((P/k).read_bytes())==digest
    write(P/'scoring.json',dict(at=now()))
    rows=[]
    prompts={}
    with (P/'primary.jsonl').open() as a,(P/'secondary.jsonl').open() as b,(P/'mapping.jsonl').open(encoding='utf8') as src:
        for aa,bb,cc in zip(a,b,src,strict=True):
            q=json.loads(cc)
            pred=json.loads(aa)
            front,wins=map_back(pred,q['order'])
            second=json.loads(bb)
            assert (front,wins)==map_back(second,[3,2,1,0])
            scores={k:measure.credit(w,0) for k,w in wins.items()}
            backup={('omit'+str(3-int(k[-1])) if k.startswith('omit') else k):
                    sum((F(i==3,len(w)) for i in w),F(0)) for k,w in second['w'].items()}
            assert scores==backup
            subset,prompt,_=q['aligned'][0][0]
            code=prompts.setdefault(prompt,len(prompts))
            near={k:v['near'] for k,v in pred['detail'].items() if isinstance(v,dict)}
            rows.append(dict(p=code,subset=subset,front=front,wins=wins,scores=scores,other=backup,
                             dominated=0 not in front,near=near,d=scores['F']-scores['A']))
    write(P/'paired.json',rows)
    summary,diagnostics,decision,err=measure.summarize(rows,align.ANCHORS)
    csvfile('summary.csv',summary)
    csvfile('diagnostics.csv',diagnostics)
    csvfile('decision.csv',[decision])
    lock()
    size=sum(f.stat().st_size for f in P.rglob('*') if f.is_file())
    assert size<1500*1024**2
    result=dict(at=now(),elapsed=time.monotonic()-START,cpu=time.process_time(),peak=budget(),bytes=size,
                error=err,decision=decision)
    write(P/'result.json',result)
    print(result,flush=True)

if __name__=='__main__':
    try:
        {'freeze':freeze,'run':run}[sys.argv[1]]()
    except Exception:
        with (P/'failures.log').open('a',encoding='utf8') as f:
            print(now(),budget(),file=f)
            traceback.print_exc(file=f)
        raise
