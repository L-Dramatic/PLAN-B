"""Freeze before decoding. The task itself binds all formulas and output restrictions."""
from control import *
import io,runpy,contextlib

def freeze():
    assert inputs()==read(R/'inputs.json')
    assert not (P/'first.json').exists() and not (P/'lock.json').exists()
    initial=guard()
    snap=snapshot()
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf):
        runpy.run_path('tests/036/synthetic.py',run_name='__main__')
    assert buf.getvalue().startswith('PASS') and snap==snapshot()
    print(buf.getvalue())
    record=dict(version='036 v1.0',frozen=snap,base='63b7df43f27e5ec64bbaf775a8fe7fa18068db8d',
        previous='00d71ff511ea7620bb6b04c1872efe4a983f0242',at=now(),tests=buf.getvalue().strip(),
        budget=dict(seconds=7200,reserve=1200,ram_GiB=4,disk_MiB=512,cores=4,charge=0,download=0,gpu=0),
        environment=dict(python=sys.version.split()[0],seed=36036,random_sampling=False,stdlib=True,device='CPU',processes=1),
        authority='Frozen TASK.md sections 1-7 in full. Seen development set, retrospective diagnostic only. No fit or threshold estimation.',
        order=['inputs bytes and locks','fiction tests','freeze','read projected 033 and 035 gaps only','seal 035 baseline','primary and diagnostics','independent aggregate checks and publication'],
        join='key, 035 hash confirmed in blocks of 256, no reassignment. 8 values of answer length per question, tokens only check shape and validity.',
        definitions='U=KS=SS=0. J=1010. V=both fixed same S answer. T=J intersect V separately by scale. Kx,Ky,Sx,Sy all a minus b. Shared B_S g only primary.',
        primary='On T count min(a,c)>max(b,d) minus min(a,d)>max(b,c). Other rows zero. E=100s/n n=1024 or 256. q=plus+minus. Q=E +/-1.96*100sqrt((q-s^2/n)/(n(n-1))).',
        sensitivity='Four independent factors [1/2,2], both directions. Native B_S on shared/native common only for decision. Far zeros any raw margin, S slot difference or absolute gap <=1e-5 in magnitude. Direct repeats all tests on own near flags.',
        groups='P/O/U by strict double pass then x>y then rest. S status groups 00 01 10 11. Fold 2 and complement. Single layers: side in T, 10|a-b|<=max(a,b), length order, cross-fold criterion overlap, A status, fold.',
        audit='FP64 Fraction vs integer denominator, strict pair relations and 16 endpoints. Count audit within 1e-8 pp, exact integers and fractions.',
        branches=['block unresolved anomaly','E<=0','0<E<3 or lower<=0 or positive folds<3',
                  'stress/common/far/a/b/close nonpositive or direct fails own conditions','direction for independent review only'],
        publication='Aggregate counts, moments, diagnostics and controls only per sections 5 and 7. Private details and up to 5 per class sorted by key. Stop at 036.')
    save(R/'protocol.json',record)
    save(P/'lock.json',dict(sha256=sha(R/'protocol.json'),initial=initial,meter=guard()))
    gate()
    print(read(P/'lock.json'))

if __name__=='__main__':
    freeze()
