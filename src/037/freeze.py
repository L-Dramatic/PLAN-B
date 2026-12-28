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
    record=dict(version='037 v1.0',at=now(),base='0bed0dbf423695df379595c76b65e410689f396b',
      frozen=snapshot(),tests=tests,history={'033':[42,18],'035':[37,15],'036':[30,10]},
      authority='Archived TASK.md sections 1-8. Earlier public results known. Seen RPR train only, never a test split.',
      fix='Pre-freeze toy plan recorded input overlap without locally rejecting it. Added explicit assertion and retested before any real parsing.',
      environment=dict(python=sys.version.split()[0],numpy=numpy.__version__,backend='scipy-openblas',threads=1,
          hashseed=37037,python_seed=37037,numpy_seed=37037,CUDA_VISIBLE_DEVICES='-1',device='CPU',dtype='FP64'),
      budget=dict(wall=10800,reserve=1200,logical_cores=4,memory_GiB=8,disk_GiB=2,charge=0,backbone=0,downloads=0),
      phases=['hashes and locks','fiction tests','freeze','new 033 order and fold S projections only',
          '8 isolated fits','independent fit audit and scale check','route anonymous new and IF',
          'blind scalar seal','open directions, 033 A edges and authorized 035 projections',
          'seal restored A R B','M X main seal','predefined diagnostics and counterexamples','export'],
      layout='035 fixed SHA256 rank, 4 blocks of 256, native-S only. No training on K. Shuffle checks 33034/33035. 3 train uses, one OOF per question.',
      order=[tag(*v) for v in slots()],model='score=s/r+h.w/k, training RMS from 1536 S rows for d and all D entries. No intercept.',
      hypothesis='Same-question grouping must beat both ordinary B (035 native-S, 650) and complete cross-question X.',
      objective='mean 4 log((2+exp(-mx_i)+exp(-my_j))/2)+w.w/8, signed x positive, y negative. M 768 diagonal, X 589056 off-diagonal. Equal marginal mass, never mix candidates across prompts.',
      optimizer='Zero start. FP64 full Newton, Cholesky explicit substitutions, residual <=1e-9(1+grad_inf), Armijo 1e-4, 30 halvings, <=60 updates, grad_inf<=1e-7. No retries.',
      audit='Independent max-shift row sums excluding self for X, loss and grad within 1e-8, scales 1e-12. All 25672 scores and 22408 gaps 1e-9(1+max magnitude), exact signs and ties. IF 160 equal groups from 1777 edges after averaging 4 fold credits. No edge pooling.',
      main='1024 OOF strict S both signs. D=min(M-B,M-X) in pp. Exact integer or Fraction differences. SE=100 sqrt((q-s^2/n)/(n(n-1))). Q +/-1.96 SE. Q* only on two full primary differences +/-2.2414 SE.',
      risks='M-B K,H,IF plus M-R K and M-A IF. Point < -2 and Q lower < -2 separately. Preserve 035 warning.',
      diagnostics='After main seal only. K/S P/O/U, weak and strong by reference signed margins. S t, absC, minimum. Old shared T=151 and rest. 10*abs(la-lb)<=max(la,lb) and complement. No selection.',
      trigger=['block integrity, numerical, consistency or resource failure','either primary difference <=0',
               'D<2, either Q* lower<=0 or either <3 wins','any point alarm','independent review only'],
      publication='Anonymous frequency and moment tables only, no item keys, edges, parameters or raw logs. Stop at 037.')
    write(OUT/'protocol.json',record)
    write(P/'lock.json',dict(at=now(),sha256=digest(OUT/'protocol.json'),prior=sig(steps)))
    lock()
    print(read(P/'lock.json'))
