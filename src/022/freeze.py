from common import *
from fetch import manifest,pins,total
import numpy,platform,subprocess
sys.path.insert(0,'tests/022')
from synthetic import tests

if __name__=='__main__':
    budget()
    assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==BASE
    prior,src=pins()
    data=manifest()
    files=[R/'TASK.md',*sorted(Path('src/022').glob('*.py')),*sorted(Path('tests/022').glob('*.py'))]
    for f in files[1:]:
        compile(f.read_bytes(),str(f),'exec')
    test=tests()
    print(test)
    cfg=dict(round='PLAN-B 022 v1.0',start=START.isoformat(),at=now(),base=BASE,
      frozen={p.as_posix():sha(p) for p in files},prior=prior,upstream=src,code_revision=GIT,revision=REV,card=read(P/'card.json'),manifest=data,
      prior_info='021 reviewed screening only. TASK 1 exploratory thresholds not transferred. No old private data or 345 held questions.',
      scope='T1 Math12K steps 1..234. A 234 rollouts plus teacher. B only after complete A lock and support: four score files and four official selections. No other datasets, generation, GPU, calls, installation or training.',
      visible='Question key fallback input exact, step, uid, output, score/acc, teacher means and lengths, metadata. No B until A lock. All positive occurrences retained. Exact original strings, stable step and line. FIFO plus occurrence verification. Raw student means, first file tie.',
      split='Big-endian SHA256 UTF8 PLAN-B-022-v1|q modulo 3 zero calibration, else evaluation. Anonymous random 12 bytes. Only calibration both sides for medians, only evaluation for performance.',
      actions='TASK 5. E 1-117 L 118-234. Highest T per half. Exact binary64 fractions. P median paired gap M difference of medians. Strict greater late. R g>0. S/G response_length else archive-wide codepoints. N more positives. Ties R. U half. Q fixed 12 group proportions per steps 59,176 and count. Single side all R. Global/local quartiles by g then h.',
      metric='TASK 6 P-R exact output hit over V2, equal question then 4 students, Vplus dilution. Best global RELSGNM, P-M, P-Q, shared and independent bounds. Each student own fsum regret, median usual, P90/99 nearest rank. Exact row, exact score, within .005, distinct outputs, omit times fixed Q and reselect baseline. No calibration performance.',
      resampling='PCG64(22022) sorted anonymous qid, 10000 row-wise whole-question draws int64; 250,9750 sorted PR,PF,PM with F reselected.',
      gate='TASK 7 first hit. Blocked; C2<128 or V2<256; shared plus gain<0.30; delta2<3 or lower<=0 or plus<0.30 or fewer than 3 positive; fewer than 3 nonworse or any J_P>1.10 J_R or nonpositive/NA omission; DF<2 or DQ<=0; research review only. Stop 022.',
      limits=dict(seconds=10800,reserve=1200,cores=4,threads=1,concurrent=3,memory_GiB=8,disk_GiB=4,external=1536*2**20,fee_CNY=0),
      environment=dict(python=platform.python_version(),os=platform.system(),numpy=numpy.__version__),synthetic=test,metadata_bytes=total(),
      commands=['python -B src/022/meter.py '+v for v in STAGES])
    save(R/'protocol.json',cfg)
    paths=[]
    for p in [*files,R/'protocol.json']:
        k='snapshot/'+p.name
        put(P/k,p.read_bytes())
        paths.append(k)
    lock('freeze',paths)
