from common import *
import platform,subprocess
import fetch,verify,publish
import numpy,pyarrow
sys.path.insert(0,'tests/019')
import synthetic

if __name__=='__main__':
    budget()
    assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==BASE
    task = R/'TASK.md'
    assert sha(task)=='10dca10e7a70fe33f5d95098e5a077f6470d81493ee0fef65dd73ef8bd08e82d'
    files = [task,*sorted(Path('src/019').glob('*.py')),*sorted(Path('tests/019').glob('*.py'))]
    frozen = {p.as_posix():sha(p) for p in files}
    for p in files[1:]:
        compile(p.read_bytes(),str(p),'exec')
    result = synthetic.run()
    print(result,flush=True)
    m = read(P/'manifest.json')
    assert m['revision']==REV and len(m['files'])==128
    cfg = dict(round='PLAN-B 019 v1.0',base=BASE,start=START.isoformat(),frozen=frozen,
        prior='018 reviewed stop U=0.373239668 pp. TASK section 1: published 72 vs 57 percent on Math12K T1, 2859 questions. Different archive, no numerical reproduction target. Only public metadata and card before freeze.',
        authority='019 only. Pinned MaxRL Polaris public shards. No previous private pools, training, inference, GPU, model or extra experiment.',
        repo=REPO,revision=REV,manifest=sha(P/'manifest.json'),card=read(P/'card.json'),anchors=[m['files'][k]['expected'] for k in ('1','2')],
        data='E 1..64, L 937..1000 inclusive, halves at 32 and 968. 4096 rows per shard, contiguous groups of 16. Prompt token equality, earliest group per window. Isolate any gts conflict. No data from 65..936.',
        stages='TASK 3-5. Metadata then freeze. Verify 1 and 1000 first. All 128 SHA and schema, bind, then rewards/pair and triples before logp. Integer quantization ties to even at 1e-6 incl EOS, Fraction comparisons, fsum sensitivity.',
        raw='All unconflicted gts intersections. 00 excluded from Q+. Keep all accepted rows, ties by row. D=100 mean(T-R), D11 also, B by hypergeometric and exact enumeration on every 11.',
        primary='Equal questions with clean support. Exclude conflicting rewards. Pass, last EOS 151643 only, at least one other token, first same-side occurrence, distinct cross-side, 10 max <= 11 min. All pairs, half ties. J=100(mean A-1/2). NA if empty.',
        diagnostics='TASK 4.4 all. Same, unmatched, matched, half cells and drops, sign strata, leave one out, once each, loop-free, unquantized separately. Flags non-EOS/full/last 32 x 4.',
        materials='Blind E b a distinct, each prompt+response<=2048. Lex first by E-b length difference then slots. Uncapped feasibility. N3>=1024 and min(SE,SL)>=512000. No export.',
        gate='Unresolved issue blocked, no partial claims. Then <1024 matched or any cell <128 support. J>=5 and all drops>0 late; J<=-5 and all drops<0 early; otherwise pause. No changes or 020.',
        limits=dict(wall_seconds=10800,early_guard=9780,reserve=900,cores=4,memory_GiB=8,disk_GiB=10,HF_bytes=MAX_HF,dependency_MiB=256,fee_CNY=0),
        environment=dict(python=platform.python_version(),os=platform.system(),pyarrow=pyarrow.__version__,numpy=numpy.__version__,thread=1),
        commands=['python -B src/019/meter.py '+t for t in 'metadata freeze fetch bind pairs score verify publish rebuild'.split()],
        release='Anonymous question counts, coarse cells, no text, row identifiers, individual lengths or scores. Unresolved input publishes only status and existing evidence.',
        synthetic=result,at=now())
    save(R/'protocol.json',cfg)
    paths = ['manifest.json','card.json']
    for p in files+[R/'protocol.json']:
        k = 'snapshot/'+p.name
        put(P/k,p.read_bytes())
        paths.append(k)
    assert all(sha(Path(k))==h for k,h in frozen.items())
    lock('freeze',paths)
