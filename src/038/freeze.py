"""Freeze input hashes, implementation, environment and decision rules before row parsing."""
from common import *

def freeze():
    import numpy
    assert inputs()==read(OUT/'inputs.json')
    steps=lines(P/'process.jsonl')
    assert [x['stage'] for x in steps]==['preflight','synthetic','numeric']
    assert all(r['exit']==0 for r in steps)
    tests={name:(P/(name+'.log')).read_text('utf8').splitlines()[0] for name in ('synthetic','numeric')}
    assert all(s.startswith('PASS') for s in tests.values())
    assert not (P/'first.json').exists()
    record=dict(version='038 v1.0',at=now(),base='2ad2a3d33e9c9e49474db7e4001fb43b45ba5e0c',
      frozen=snapshot(),tests=tests,history={'033':[42,18],'035':[37,15],'036':[30,10],'037':[39,16]},
      authority='Archived TASK.md sections 1-7. Earlier public results known. Seen RPR train only, never a test split.',
      environment=dict(python=sys.version.split()[0],numpy=numpy.__version__,backend='scipy-openblas',threads=1,
          hashseed=38038,python_seed=38038,numpy_seed=38038,CUDA_VISIBLE_DEVICES='-1',device='CPU',dtype='FP64'),
      budget=dict(wall=10800,reserve=1200,logical_cores=4,memory_GiB=8,disk_GiB=2,charge=0,backbone=0,downloads=0),
      phases=['hashes and locks only','fiction tests','freeze','new 033 order, train K/S projections and length blocks',
          '12 isolated fits','independent fit audit and shared scale check','route anonymous new and IF',
          'blind scalar seal','open directions, A edges and restricted 035/037 fields',
          'seal restored A R B M X','P J L main seal','predefined diagnostics and counterexamples','export'],
      layout='035 SHA256 rank four folds of 256. 33034/33035 permutation checks. K then S, x then y. Each training fold set sorted per TASK 3.1.4, 8 groups of 96, 48 blocks of 16. Each question in 3 training sets and 1 evaluation set.',
      order=[tag(*v) for v in slots()],model='score=s/r+h.w/k, shared RMS of d and all D entries on 3072 training rows. No intercept.',
      hypothesis='K to S matched alignment J must beat both mixed controls P,L and known B=650 M=654 on S.',
      objective='4 mean softplus(-m) + w.w/8 plus mean squared signed K-S difference/8 for J (1536 matched) or L (23040 distinct ordered within-block same-direction pairs). No extra term for P. No tuning.',
      optimizer='Zero start. FP64 full Newton, Cholesky explicit substitutions, residual <=1e-9(1+grad_inf), Armijo 1e-4, 30 halvings, <=60 updates, grad_inf<=1e-7. No retries.',
      audit='Explicit independent per-block loss and gradient within 1e-8, scales 1e-12. All 38508 scores and 33612 gaps within 1e-9(1+max magnitude), exact signs and ties. IF 160 equal groups from 1777 edges after averaging 4 fold credits.',
      main='1024 OOF strict S both signs. D=min(J-B,J-M,J-P,J-L) pp. Exact integer or Fraction. SE=100 sqrt((q-s^2/n)/(n(n-1))). Q +/-1.96 SE. Q* only four primary differences +/-2.498 SE.',
      risks='J-B K,H,IF plus J-R K and J-A IF. Point < -2 and Q lower < -2 separately. Preserve 035 and 037 warnings.',
      diagnostics='After main seal. K/S shifts, P/O/U transitions, alignment and energy, old 198/157/669 and separately 421/603 as known in advance. No selection.',
      trigger=['block integrity, numerical, consistency or resource failure, no retries','D<=0',
               'D<2, any Q* lower<=0 or any <3 wins','any point alarm','independent review only'],
      publication='Anonymous frequency and moment tables only, no item keys, edges, parameters or raw logs. Stop at 038.')
    write(OUT/'protocol.json',record)
    write(P/'lock.json',dict(at=now(),sha256=digest(OUT/'protocol.json'),prior=sig(steps)))
    lock()
    print(read(P/'lock.json'))
