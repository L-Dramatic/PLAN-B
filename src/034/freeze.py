"""No private rows before this step. Only digests, lock metadata and synthetic test logs."""
import torch
from common import *
def run():
    assert inputs()==read(P/'precheck.json') and not (P/'opened.json').exists()
    write(OUT/'inputs.json',inputs())
    tests={}
    for earlier,key in [('synthetic','test_public'),('numeric','test_cpu')]:
        data=(P/(key+'.log')).read_text(encoding='utf-8-sig').strip()
        assert data.startswith('PASS') and data==(P/(earlier+'.log')).read_text(encoding='utf-8-sig').strip()
        tests[key]=data
    proto=dict(version='034 v1.0',authority='TASK.md sections 1 through 7 inclusive, original bytes',at=now(),
       base='c552da870283cbb24db9b8da05e1ca1f614ffc3d',prior='6aedf47e251640c3a7d5979fbc74e2eab638fc64',
       frozen=snapshot(),environment=dict(python=sys.version.split()[0],torch=str(torch.__version__),
           hashseed=34034,python_seed=34034,torch_seed=34034,CUDA_VISIBLE_DEVICES='-1',device='cpu',dtype='float64',
           threads=torch.get_num_threads(),interop=torch.get_num_interop_threads()),
       preflight='Two legacy synthetic PASS lines inadvertently displayed by wrapper. No research records. Fixed before freeze and checked both 034 tests again.',
       tests=tests,cache_order=['033 byte digests only','old after protocol','new guard and A/B/T weights after all fits and diagnostics','questions and edges after all predictions'],
       design='512 adjacent groups, 16 repeats, bit = SHA256(ASCII plan-b-034-v1|{b}|{g}|{strategy})[0] & 1, decimal unpadded, xor half. D 01/23 U 03/12. sorted row order. 1024 rows per fit, 512 x and 512 y. Each complement covers full pool. Repeat is the unit.',
       shuffle_checks=[33033,33034,33035],scales='all 2048 old K rows only, r=rms(d), k=rms(D entries); fixed, replay tolerance 1e-12',
       heads='B primary s/r + dot(h,w)/k, T sensitivity dot(h,w)/k. No intercept or tuning. Zero start 1024 weights. No backbone.',
       fits=128,order='b,half,D/U,B/T',loss='mean 4 softplus(-u*g) + ||w||^2/8, lambda .25. Newton Cholesky Armijo 1e-4 step 1 halve <=30, <=60 updates. gradient infinity <=1e-7. autograd and objective diff <=1e-8',
       diagnosis='theta zero gradient variance, direct and sign sum, 1e-9 scaled tolerance. 033 flow, joint and A subgroups per section 6 only.',
       predictions='physical order, single candidate; restore only after seal. compare direct g to 1e-8*(1+abs(g)) with exact signs and ties.',
       metrics='B D-U S strict double pp, 1024 seen questions. Average hard indicators over complements then 16 draws. Q +/-1.96 paired question SE and Rng +/-2.132 repeat SE separate. IF 1777 edges then 160 equal questions. T same, K H mean and IF checks. A and full B/T reference only.',
       stops=['block unresolved integrity isolation budget convergence or verification failures; no replacements',
              'delta<=0','delta<2 or either lower<=0 or <12 positive draws',
              'T<=0 or B H or mean decline or IF DU or DA below -2 pp','external review only; flag any IF lower below -2'],
       resources=dict(seconds=10800,reserve=1200,cores=4,RAM_GiB=8,disk_GiB=2,fee=0,download=0,gpu=0),
       privacy='aggregate only. No datasets or holdouts. No 035.')
    write(OUT/'protocol.json',proto)
    write(P/'lock.json',dict(at=now(),sha256=digest(OUT/'protocol.json')))
    lock()
    print(read(P/'lock.json'))

if __name__=='__main__':
    cpu()
    meter('freeze',run)
