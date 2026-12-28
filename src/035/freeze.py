"""Byte commitments before reading any private row."""
from common import *
import numpy as np

def freeze():
    assert not (P/'first.json').exists()
    assert read(OUT/'inputs.json')==inputs()==read(P/'precheck.json')
    tests={}
    stages=lines(P/'process.jsonl')
    assert [d['stage'] for d in stages]==['preflight','synthetic','numeric']
    for row in stages:
        f=P/(row['stage']+'.log')
        assert row['exit']==0 and row['log_sha']==digest(f)
        if row['stage']!='preflight':
            first=f.read_text(encoding='utf8').splitlines()[0]
            assert first.startswith('PASS')
            tests[row['stage']]=first
    assert all(x['exit']==0 for x in stages)
    cfg=dict(version='035 v1.0',authority='TASK.md original bytes, sections 1 through 8',at=now(),
        base='cb457629389f012d6939e3a5873cb3701f9b2309',previous='4b76d5c24a19c907ed13287c027107861ce34b01',
        prior_objects={'033':[42,18],'034':[47,21]},frozen=snapshot(),tests=tests,
        correction='Before real data: repaired toy lock mock and captured worker accounting separately from launcher. Original test evidence retained. Both suites repeated.',
        environment=dict(python=sys.version.split()[0],numpy=np.__version__,backend=np.__config__.CONFIG['Build Dependencies']['blas']['name'],
           dtype='FP64',device='cpu',CUDA_VISIBLE_DEVICES='-1',OMP=1,MKL=1,OpenBLAS=1,Rayon=1,
           python_seed=35035,numpy_seed=35035,hashseed=35035),
        cache='seven 033 files and five stage locks plus protocol anchor, no raw input, no old training pool',
        phases=['digests only','new data for fixed training projections and sealed routes','16 isolated fits plus separate derivative checks',
           'route new held-fold feeds and IF after fit seal','blind 60697 scores','open directions and A IF graph only after joint score seal'],
        folds='sort SHA256(b"plan-b-035-v1|"+key.encode("utf8")), break ties on raw key bytes; consecutive blocks of 256. Preserve canonical order within train and OOF.',
        shuffle_checks=[33034,33035],order=[tag(*j) for j in slots()],training='768 questions per arm x 2 rows, x +1, y -1, always a minus b. 1024 weights start at zero, no bias',
        scale='shared RMS of d and of all elements of D over both training materials, native over supervised material only. fixed per fold. independent scale check abs or rel 1e-12',
        loss='4 mean logaddexp(0,-u*(d/r+Z@theta)) + norm(theta)^2/8. Full Newton lambda 1/4, lower Cholesky with explicit substitutions, residual 1e-9*(1+norm_inf(grad)), Armijo 1e-4 from 1, halve at most 30, gradient <=1e-7 before and after up to 60 updates',
        verification='independent signed block einsum and fsum objective and derivative discrepancies <=1e-8. scalar and gap tolerance 1e-9*(1+max(abs(x),abs(y))) plus exact signs/ties. 20480 new gaps and 30209 IF',
        metrics='M train by evaluation. shared delta SS-KS only, C KK-SK, I delta+C, G KK-KS, R KK-SS. paired question Q +/-1.96 SE, 1024 pooled, 256 per fold, IF 160 question means after averaging 4 heads. native sensitivity. No selection.',
        stops=['block any unresolved anomaly or any real native crash, incomplete fit, leak or verification failure. No retry after such events.',
               'delta<=0','delta<3 or Q lower<=0 or <3 positive folds or native<=0',
               'C>2 or H S-K, IF S-K, IF S-A below -2','independent-source review only. Both scales flag any corresponding favorable lower below -2, also G<=0'],
        budget=dict(seconds=10800,reserve=1200,logical_cores_max=4,ram_GiB=8,disk_GiB=2,gpu=0,charge=0,download_bytes=0),
        publication='aggregate only, no per-item hashes. All data are previously seen development data. Stop at 035.')
    write(OUT/'protocol.json',cfg)
    write(P/'lock.json',dict(at=now(),sha256=digest(OUT/'protocol.json')))
    lock()
    print(read(P/'lock.json'))
