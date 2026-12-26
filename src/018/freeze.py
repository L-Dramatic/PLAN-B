"""Test and seal immutable inputs, policy and both implementations before real records."""
from ledger import *
import platform,domain,bind,blind,isolate,score,verify,optimize,release,rebuild
sys.path.insert(0,'tests/018')
import oracles

if __name__=='__main__':
    budget()
    assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==BASE
    h = history()
    task = R/'TASK.md'
    assert digest(task)=='ab6b7528aca95b1cd3b6a7f84b0c531c517d332ed3b89e17453b51c7532c17eb'
    files = [task,*sorted(Path('src/018').glob('*.py')),*sorted(Path('tests/018').glob('*.py'))]
    frozen = {f.as_posix():digest(f) for f in files}
    for f in files[1:]:
        compile(f.read_bytes(),str(f),'exec')
    result = oracles.tests()
    print('Synthetic',result,flush=True)
    table = P/'snapshot/domain.bin'
    dump(table,domain.domain())
    assert all(digest(Path(k))==v for k,v in frozen.items())
    cfg = dict(round='PLAN-B 018 v1.0',base=BASE,start=START,history=h,frozen=frozen,policy=digest(table),
        version='bec3c220b7cff337efa1bcba308318e74365eb7f',
        authority='018 only. TASK sections 1-9. Read-only 011 H4 H1 A4 A1 raw, pools, shared mapping and locks. 017 public anchors, domain and scores for verification, lock metadata. No other pool.',
        prior='Both sets exposed. Prior 011-014 scheduling, 016 stopped, 017 independent review stopped. 017 U 0.183415752 pp, G +0.023094842. Exploratory values in TASK section 1 include labeled source contrasts and length ratios. No holdout.',
        input='HMMT Feb 2025 and APO_AIME24. 30 distinct each, normalized prompt for private pairing. Strict str equality. 128 per model. First Qwen3-4B-Instruct-2507 four without replacement. O stop, R four of remaining 124, S independent four of 128 Qwen3-1.7B. No random draws, repeats or seed.',
        method='States 4 31 22 211 1111 only. All 25 linear winner maps from 109 multisets, split ties over answers. Integer masses, 840 credit scale. Tuple convolution with length moments vs split-eight descending product and coefficient division. Validate first moments and 017 S full/safe and marked by set.',
        selection='Per scope, mean joint gain before max over w per state and source. Tie closest to 1/2 then larger w. Full token costs always. M after h. Mix ex ante convex hull, state stopping and weights allowed on both sides. No answer or qid in policy.',
        primary='60 equal questions. TASK 6-8. U pp via equal-net inverses vs rectangular price grid. Lowest t then O R S. Positive zero-cost fallback geometry plus primal at grid. Mix primal alpha. J at rho=17/40 and 1 via rays and projected upper hulls, smallest budget. Exact fractions.',
        gate='Integrity first. U<1/2 pp stop. Else J17>=1/4 pp and strict positive clean and all 60 deletion J17 for discussion, otherwise pause. All cases stop at 018.',
        diagnostics='H A separately, clean on all (zero difference for any No/ERR/empty/zero in either batch, original denominator and costs), 60 omissions. Full refits. Coverage, corrections, harm, equal weights, joint state costs. No R-S joint path.',
        output='Anonymous sufficient statistics only. No pools, labels, per-slot lengths, raw identifiers, full histograms or private logs.',
        safety='First unresolved error or limit stops as inconclusive. Preserve errors, versions, refreeze and rerun after implementation fixes only. No GPU, download, installation, payment, training, inference or tuning. Git sync only.',
        limits=dict(wall_seconds=7200,logical_cores=4,memory_GiB=8,new_disk_GiB=2,fee_CNY=0),
        wrapper='Serial runpy timer, guards 6900 seconds, 6 GiB process, 1536 MiB round directories. No deductions.',
        environment=dict(python=platform.python_version(),os=platform.system(),numeric_threads=1,dependencies='standard library'),
        commands=['python -B src/018/'+k+'.py' for k in 'freeze bind blind isolate score verify optimize release rebuild'.split()],
        preflight='No known failures.',synthetic=result,frozen_at=time18())
    save(R/'protocol.json',cfg)
    copies = [table]
    for f in files+[R/'protocol.json']:
        path = P/'snapshot'/f.name
        put(path,f.read_bytes())
        copies.append(path)
    seal('freeze',copies)
