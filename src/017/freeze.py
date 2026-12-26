"""Freeze both algorithms, selector and full synthetic domain before any observations."""
from ledger import *
import platform,domain,export17
import bind,blind,isolate,score,verify,choose,report,release,rebuild
sys.path.insert(0,'tests/017')
import oracles


if __name__=='__main__':
    budget()
    assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==BASE
    h = history()
    task = R/'TASK.md'
    assert digest(task)=='aac129c7894beb18670e620a034514216c073ba7b5720137a22d00a563fa412e'
    files = [task,*sorted(Path('src/017').glob('*.py')),*sorted(Path('tests/017').glob('*.py'))]
    frozen = {f.as_posix():digest(f) for f in files}
    for f in files[1:]:
        compile(f.read_bytes(),str(f),'exec')
    result = oracles.tests()
    print('Synthetic',result,flush=True)
    domain_digests = {}
    copies = []
    for k,v in domain.tables().items():
        path = P/'domain'/(k+'.csv')
        put(path,export17.csv_bytes(v))
        domain_digests[k] = digest(path)
        copies.append(path)
    assert all(digest(Path(k))==v for k,v in frozen.items())
    cfg = dict(round='PLAN-B 017 v1.0',base=BASE,start=START,history=h,frozen=frozen,domain=domain_digests,
        version='bec3c220b7cff337efa1bcba308318e74365eb7f',
        authority='User authorized 017 only. TASK sections 1 through 8. Local 011 H4 H1 A4 A1 raw, feature pools, shared mapping, required locks and isolated labels only.',
        prior='011-014 scheduling exposure. 016 4B correctness seen. 016 V 7/12000 vs 30 threshold, 366/668 neither, post-hoc 27 ceiling from task. Old rule stopped. No new holdouts.',
        input='HMMT Feb 2025 and APO_AIME24. 30 distinct questions each. Whitespace normalized prompts for pairing only. Strict str equality. Qwen3-4B-Instruct-2507 (4) and Qwen3-1.7B (1). 128 per source, independent uniform 4-subset product. No sequences or seeds. Pay 4 sum(length)/128 per model.',
        method='All 109 unordered multisets. Exact rational arrangement, coexisting types, all boundaries including outer intersections. w in [0,1], b in [0,5]. k-way equal credit over answers. All positions including duplicates. 840 scaled integer credit. DP and independent coefficient division plus rank counts.',
        selection='B b=0, P entire domain. Freeze each source alone for all fits and omissions before applying on targets. Highest total then ascending (b,abs(w-1/2),-w).',
        primary='U mean of within-set P minus B optima (pp). G mean of both transfers (pp). Equal questions then equal directions. U<1/2 stop. Otherwise require G>=1/4, both directions positive, all 60 omissions positive, clean G positive. Stop in every case. No 018.',
        diagnostics='TASK 7. Refit after one deletion. Non-renormalized no-special mass excludes No ERR empty and zero positions, original denominator, fixed full source fits. Separate weight, bonus, target linear reference. Credit by gold origin, unchanged sets vs unique swaps vs ties, patterns, single to shared loss, question concentration, examples.',
        output='Anonymous per-question signature credits, expected work and coverage. Z and marked masses only aggregated by target. No raw histograms or mappings. Private evidence retained locally.',
        safety='First conflict stop inconclusive. No tuning or extension. Preserve faults and old versions. No network except PLAN-B Git. No GPU, installation, training or inference.',
        limits=dict(wall_seconds=7200,logical_cores=4,memory_GiB=8,new_disk_GiB=2,fee_CNY=0),
        wrapper='Serial runpy timer, early guards 6900 seconds, 6 GiB process, 1536 MiB round directories. No deductions.',
        environment=dict(python=platform.python_version(),os=platform.system(),numeric_threads=1,dependencies='standard library'),
        commands=['python -B src/017/'+k+'.py' for k in 'freeze bind blind isolate score verify choose report release rebuild'.split()],
        preflight='Before actual observations: direct example lookup at (1/2,1) replaced with signature check because this is not a raw grid point. Unanimous toy detected membership lookup at whole signature instead of selected Z. Fixed and reran full tests before freeze.',
        synthetic=result,frozen_at=time17())
    save(R/'protocol.json',cfg)
    for f in files+[R/'protocol.json']:
        path = P/'snapshot'/f.name
        put(path,f.read_bytes())
        copies.append(path)
    seal('freeze',copies)
