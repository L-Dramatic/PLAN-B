"""Run invented examples before freezing both stages. Never opens V data."""
from lock16 import *
import platform,numpy as np
sys.path.insert(0,'tests/016')
from synthetic import test


if __name__=='__main__':
    budget()
    assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==BASE
    a = anchors()
    task = R/'TASK.md'
    assert digest(task)=='8898c8bbc46becf36b4cd4691dfaacf49e82b4371d0410bd45281ed99108fb56'
    files = [task,*sorted(Path('src/016').glob('*.py')),*sorted(Path('tests/016').glob('*.py'))]
    frozen = {f.as_posix():digest(f) for f in files}
    for f in files[1:]:
        compile(f.read_bytes(),str(f),'exec')
    import bind,blind,isolate,score,result
    checks = test()
    tests = P/'tests.json'
    save(tests,dict(time=time16(),tests=checks,passed=True))
    print('Synthetic pass',checks,flush=True)
    notice = task.read_text('utf8')
    assert all(digest(Path(k))==h for k,h in frozen.items())
    cfg = dict(round='PLAN-B 016 v1.0',base=BASE,start=START,anchors=a,frozen=frozen,
        history='001-015 unchanged. 015 stopped after review. 011-014 scheduling exposure. No evidence of this V scoring in prior project reports.',
        prior=notice.split('**先验披露。**')[1].split('相关工作')[0].strip(),
        policy='TASK sections 1-7 binding. Qwen3-4B-Instruct-2507 only. Same four-completion stop and cost for all. E,L,U,R,I,S,G, H and HU hindsight (ties E). T switches E to L iff h in 0011/0101/0110 and C4 strictly below 32768. No continuation, exclusion, sampling or tuning.',
        stage_D='009 locked DAPO features, original mapping, labels and raw, permutations plus required locks. 015 repeat checks after scoring only. 200 questions x 200. Original 5 folds. Require J>=1/4 pp, sides >0, min 200 deletions >0, clean >0. Otherwise stop before V.',
        V_authorized=True,stage_V='Conditional user authorization. Only after passing D lock, 011 H4 and A4 pool, bin, matching raw and necessary locks. 30 questions each, disjoint after whitespace normalization incl D. No H1 A1 or new data. Both cells blind together before raw and labels. Each cost band >=30 ties and >=5 questions else blind support only. Pooled J>=1/4 pp, clean>0, 60 omissions positive, each cell T-E>0. No 017.',
        sampling='Per cell and seed 0..99 once RandomState, fresh arange(128) shuffled per original row. Verify locked bytes. A[:32],B[32:64], remaining positions integrity only. Exact str equality.',
        primary='100*(K_T-max K_other)/N pp. All paths via equal question weighting, U exact halves. Reselect all baselines and hindsight in each scope. Validate both clocks and raw scores, two count procedures, min identities, 015 totals and bounds exactly.',
        diagnostics='TASK 5 and 7. Both sides, original folds or cells, every question omitted, tie patterns and u, fees, anomalies, movement and first counterexamples. Clean replaces flagged scores by E. Shared-support r, harmonic weights, maximum share and HHI at 1 and 5 rows per band.',
        safety='Stop and preserve first discrepancy on invalid input, leakage, missing evidence, mismatch or budget risk. No external access except project Git.',
        limits=dict(seconds=7200,logical_cores=4,memory_GiB=8,new_disk_GiB=2,fee_CNY=0),
        environment=dict(python=platform.python_version(),numpy=np.__version__,os=platform.system(),threads=1),
        commands=['python -B src/016/freeze.py']+['python -B src/016/'+k+'.py '+s for s in ('D','V') for k in ['bind','blind','isolate','score','result']]+['python -B src/016/rebuild.py'],
        wrapper='runpy timer per stage. V commands conditional on D pass, V isolate/score/result conditional on joint support. Early limits 6900 seconds, 6 GiB per serial process, 1536 MiB round directories.',
        synthetic=read(tests),frozen_at=time16())
    cfg['repair'] = dict(initial_protocol='9a57290a0bd2666aa86443ae1100ef705b7e05946232bb1e4e7711a5e9dd4bc4',
        first_failure='D result entry import of unused validate from wrong module after score seal. No aggregate reached.',
        seen='Blind totals 765/1105 ties on 59/90 questions and successful scoring checks. No new outcomes inspected. V unopened.',
        change='Remove only unused import and smoke-test module imports. Preserve first run locally. Re-freeze and repeat full regression with same time origin and no scientific changes.')
    save(R/'protocol.json',cfg)
    snap = []
    for f in files+[R/'protocol.json']:
        copy = P/'snapshot'/f.name
        put(copy,f.read_bytes())
        snap.append(copy)
    seal('freeze',snap+[tests])
