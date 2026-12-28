"""Synthetic-only acceptance and pre-parse seal."""
from common import *
from views import INTRO
import subprocess,shutil

def freeze():
    assert not (P/'first.json').exists()
    tests=[]
    for mode in ('basic','parquet','template'):
        # Resolve the separate Arrow reader via PATH, not the CUDA executable directory.
        engine=shutil.which('python') if mode=='parquet' else sys.executable
        result=subprocess.check_output([engine,'-B','tests/032/synthetic.py',mode]).decode().strip()
        assert 'PASS' in result
        tests.append(result)
    bench=read(P/'preflight.json')
    assert bench['tokens']<=32768 and bench['calls']==10
    assert bench['load']['keys']==311 and bench['load']['params']==596050944
    assert bench['usage']['reserved']<=6*1024**3
    info=inputs()
    if not (OUT/'inputs.json').exists():
        write(OUT/'inputs.json',info)
    assert read(OUT/'inputs.json')==info
    cfg=dict(at=now(),base='68100807347cf38ba187b916053e27bef8e8fdf1',prior='a061684b44bf15a4b94199c175bfb5435a951ac1',
        frozen=snapshot(),task='Original TASK.md v1.0 all sections binding, 031 reviewed, 030 stop 3 retained.',
        synthetic=tests,preflight=bench,seed=32032,
        pool='Only Microsoft RPR pinned train 10167 rows. Project id,prompt first. NFC LF outer trim. Exclude '
             'all groups in first 256 physical rows. Representative min numeric id then row. Rank by SHA256 UTF8 '
             'of plan-b-032-v1 then LF then normalized prompt, UTF8 tie. First 2048 groups only.',
        pairing='Adjacent fixed pairs. Both directions exchange only context keeping slot, own prompt and answers. '
                'Reject whole pair if empty, same normalized answers or opposite contexts, matched slots identical '
                'across questions, normalized answer pair repeated within pair or among retained, template boundary, '
                'body rewrite beyond native leading LF or any >1536 tokens. Stop at 512 qualifying pairs.',
        wrapper=INTRO+'{context}\\n\\nRequest:\\n{prompt}',layout='R P / Kx Ky Sx Sy / a b. One Random(32032) stream, '
                '16 permuted per receiver. Anonymous model input only. Score, seal and verify before restoring direction.',
        forward='Single unpadded all ones, final position scalar. Built-in classifier, local only, FP32 deterministic '
                'eager, no cache/training/TF32. Bucket maxima at 256/768/1536 times counts including review, '
                '1.25x +120+900+1200. Rebuild first two pairs, reverse 64. Nonzero requires review, tolerance 1e-5.',
        measure='d=a-b for every slot. H=max(y)<0<min(x). W=max(y)<min(x) excluding H. X=neither, '
                'both Kx>Ky and Sx>Sy. F=other. J=H+W. Unique primary W(R)-W(P) pp over 512 exchange group '
                'means. Paired SE and +/-1.96SE. Integer denominator check, four cross comparisons, five bins '
                'of 2v for W,J,H,X,F. Exact except SE and limits tolerance 1e-8.',
        diagnostics='4x4 R to P. R K/S x+, y-, tie half, strict double and reverse, same choice, ties, '
                'joint and either reversal. Robust W on [1/2,2]^4. Near min abs gap <=1e-5 including '
                'cross boundary and within-expression gaps. a shorter/equal/longer, close if 10*abs diff<=max. '
                'Original standalone token lengths. Context multisets and per-receiver token differences.',
        decision=['execution blocked','W delta <10 pp or lower <=0','J delta <=0 or robust W all delta <=0',
                  'review only. No further experiment in any branch.'],
        limits=dict(seconds=14400,delivery_s=1200,analysis_s=900,logical_cores=4,RAM_GiB=12,disk_GiB=5,
                    CUDA_reserved_GiB=6,formal_calls=16384,formal_tokens=25165824,extra_tokens=131072,
                    preflight_tokens=32768,review_tokens=98304,download_MiB=40,dependencies_MiB=128,CNY=0),
        release='Reviewed original code, task, tests, anonymous aggregates only. No examples or identifiers. '
                'Suppress subgroup breakdowns if fewer than five receivers. No test split.')
    write(OUT/'protocol.json',cfg)
    write(P/'lock.json',dict(at=now(),sha256=digest(OUT/'protocol.json')))
    print(tests,read(P/'lock.json'),flush=True)

if __name__=='__main__':
    meter('freeze',freeze)
