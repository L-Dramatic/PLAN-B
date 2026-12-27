"""Freeze only after the entirely synthetic preflight, before first projection."""
from common import *
from views import WORDS
import subprocess

def freeze():
    tests=subprocess.check_output([sys.executable,'-B','tests/030/synthetic.py']).decode().strip()
    assert tests.endswith('PASS')
    bench=read(P/'preflight.json')
    assert bench['load']['missing']==bench['load']['extra']==0
    assert bench['tokens']<=32768 and bench['usage']['reserved']<=6*1024**3
    meta=inputs()
    if not (OUT/'inputs.json').exists():
        write(OUT/'inputs.json',meta)
    assert read(OUT/'inputs.json')==meta
    cfg=dict(at=now(),base='8c2eed0f5adeea3b69ab0330d478134d829af362',prior='46160508fb4d49ac65ed77636699c4e53c05b8b2',
        task='TASK.md v1.0 sections 1-8 binding',frozen=snapshot(),synthetic=tests,preflight=bench,
        question='Does C=A-G improve directed instruction-following preference pair accuracy over A?',
        seed=30030,design='Only Single_Turn with one user and no real history. NFC LF outer trim, '
        'SHA256 of UTF8 plan-b-030-v1 followed by LF then normalized user. Canonical JSON UTF8 first ID. '
        'First 240 groups only. Stop immediately at first 160 eligible (minimum 120). '
        '2-8 responses with distinct IDs. All four views <=1536 complete tokens per candidate. No truncation.',
        templates=WORDS,render='English then Chinese. Choose Chinese iff any U+4E00..U+9FFF. A unchanged. E adds two LF. '
        'One user and assistant, default chat template without generation prompt. No second thought wrapper. '
        'Exclude role delimiters, embedded closing thought marker or template rewrite beyond native leading LF handling.',
        isolation='Single Random(30030) stream. Anonymous unpadded single-sequence IDs. All ones mask. Raw FP32 logit only. '
        'Lock all inputs, scores and orderings before selected labels. Rebuild first 8 x first 2 x four, reverse pass.',
        resource=dict(cpu=4,RAM_GiB=12,added_GiB=8,local_CUDA=1,reserved_GiB=6,seconds=14400,reserve=1200,
                      external_bytes=2684354560,packages_MiB=768,expense=0,main_calls=5120,main_tokens=7864320,
                      extra_tokens=131072,review_tokens=98304),
        estimate='Max synchronized seconds per synthetic length bucket 256/768/1536. Include review, multiply by 1.25 plus load allowance.',
        metric='Unique directed chosen over rejected ID edges, no closure. Half credit only on exact equality. '
        'Question mean, d=C-A. delta=100 sum d/N, U and H from positive and negative masses. '
        'SE=100 sqrt((sum d^2-(sum d)^2/N)/(N*(N-1))). +/-1.96. No edge-level independence.',
        comparisons=['C-A','C-E','C-M','C-G','Cp-A'],derived='C=A-G, M=(A+E)/2, Cp=A-V. '
        'Strict win and normalized diagnostic. Absolute margin <=1e-5 as tie for sensitivity only. '
        'Label distance one vs more. Chosen standalone response length longer/equal/shorter. '
        'Concentration=sum squared shares of negative question gaps.',
        stop=['execution failure','U<2','delta<2 or low<=0','C<=max(G,E,M) or Cp<=A','review only'],
        release='Only reviewed original artifacts and non-reconstructive aggregates. No private text, labels, IDs or scores.')
    write(OUT/'protocol.json',cfg)
    write(P/'lock.json',dict(at=now(),sha256=digest(OUT/'protocol.json')))
    print(tests,cfg['at'],read(P/'lock.json'))
if __name__=='__main__':
    meter('freeze',freeze)
