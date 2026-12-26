from common import *
from history import history
import platform,subprocess,pyarrow,numpy
sys.path.insert(0,'tests/020')
import synthetic

if __name__=='__main__':
    budget()
    assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==BASE
    task = R/'TASK.md'
    assert sha(task)=='45f10a7d9117f70968f9c9054407efc638d58a05ffeec35b7dea2b01a59dff91'
    files = [task,*sorted(Path('src/020').glob('*.py')),*sorted(Path('tests/020').glob('*.py'))]
    frozen = {p.as_posix():sha(p) for p in files}
    for p in files[1:]:
        compile(p.read_bytes(),str(p),'exec')
    result = synthetic.tests()
    print(result,flush=True)
    old = history()
    cfg = dict(round='PLAN-B 020 v1.0',base=BASE,start=START.isoformat(),frozen=frozen,history=old,
        prior='019 reviewed J +47.063387567 pp on 1052, 794 triples insufficient. TASK 1: 575/803 complete late separation, 0 reverse and 57/2824 early top choices. Existing label exposure, not a new holdout.',
        authority='020 only, local 019 shards, binding projection after D, integrity locks and public reconciliation only. Offline except PLAN-B Git. No new data, model calls, training, GPU, tuning, services or installation.',
        repo=REPO,revision=REV,windows=['E1 1-32','E2 33-64','L1 937-968','L2 969-1000'],
        stages='A digest and synthetic freeze. B step uid prompt ids, exact private keys, 4978 evaluation and 11406 single per side. C responses only. D logp only, all actions frozen. Then bridge, E score/acc and 019 checks. Independent verification, public rebuild and review.',
        eligibility='16 slots. Complete length 2..4096, final EOS 151643 only. First slot per exact token sequence per side, no reward filter. All distinct pairs with 10 max <= 11 min, E/L and within unordered. No context limit.',
        rules='Float64 micro rounding ties to even incl EOS. Fraction. Reference per half all retained single-window answers equal weight. C midrank, M usual median shift. R raw, L E U second first half, S G short long. Ties half; no sampling. Within R C S. Nearest ranks at 5 25 75 95, conventional median.',
        anchors='TASK 3E all mandatory checks before reporting. SHA-verified opcode projection of first dictionary only, no prior label features before action lock.',
        primary='Qpm both 10 and 01. Equal pairs per direction, directions and questions. B in percent. G=B_C-max(50,B_R,B_S,B_G,B_M) overall, list all ties including E L U at 50. Refit strongest after each cell deletion.',
        gate='Blocked if invalid. Else Qpm<256 or cell<32 support. Else BC>=55 G>=3 and all omitted G>0 signal; otherwise stop. Compare actual V_C to L and R separately. Stop at 020. Empty denominator NA.',
        diagnostics='TASK 4.2-4.3. Qstar all pairs including 00/11. Fix/harm vs L; C-R half changes; per-question blind quota C R M; all and common class shares; windows and common scope; per-question global-baseline loss. Loop deletion and 20 max <=21 min separately using fixed actions plus original pairs on reduced support.',
        limits=dict(wall_seconds=7200,early_guard=6250,reserve=900,cores=4,memory_GiB=8,disk_GiB=3,fee_CNY=0),
        environment=dict(python=platform.python_version(),os=platform.system(),pyarrow=pyarrow.__version__,numpy=numpy.__version__,thread=1),
        commands=['python -B src/020/meter.py '+t for t in STAGES],
        release='Stable qid, half cell, pooled category and within counts only. Keep all private observations and candidate scores local. Preserve first error. No partial claims.',
        synthetic=result,at=now())
    save(R/'protocol.json',cfg)
    paths = []
    for p in files+[R/'protocol.json']:
        k = 'snapshot/'+p.name
        put(P/k,p.read_bytes())
        paths.append(k)
    assert all(sha(Path(k))==v for k,v in frozen.items())
    lock('freeze',paths)
