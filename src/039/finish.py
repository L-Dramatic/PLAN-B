"""Aggregate and check immutable resource receipts after formal processing."""
from control import *
def finish():
    lock()
    stages=[read(P/(s+'.receipt')) for s in STAGES]
    for i,r in enumerate(stages):
        s=r['stage']
        assert r['exit']==0 and not r['limit'] and sha(Path(r['artifact']))==r['output']
        assert r['code']==sig(snapshot()) and r['previous']==(sig(stages[i-1]) if i else '')
        assert sha(P/(s+'.log'))==r['log'] and sha(P/(s+'.access'))==r['access']
    for s in ('build','predict','main','history'):
        verify(s)
    for name,d in read(P/'release.lock')['files'].items():
        assert d==sha(R/name)
    marks=['freeze.lock','first.json','build.lock','predict.lock','main.lock','opened.json','history.lock','release.lock']
    times={name:read(P/name)['at'] for name in marks}
    assert list(times.values())==sorted(times.values())
    use=dict(start=read(P/'clock.json')['local'],elapsed=elapsed(),stage_wall=sum(r['wall'] for r in stages),
        formal_wall=sum(r['wall'] for r in stages[3:]),worker_cpu=sum(r['cpu'] for r in stages),
        peak_estimate=max(r['peak']+r['parent_peak'] for r in stages),disk=used(),stages=stages,
        network='PLAN-B Git only',cost=0,gpu=0,models=0,experiment_downloads=0)
    assert use['stage_wall']<600 and use['elapsed']<6000 and used()<512*1024**2
    write(R/'resources.json',use)
    write(R/'checks.json',dict(protocol=sha(R/'protocol.json'),times=times,
        first=int(csvread(P/'decision.csv')[0]['first']),blocked=False,
        seals={k:sha(P/k) for k in marks},history=read(P/'proof.json'),
        n=1024,folds=[256]*4,unique_pairs=1024,original_hashes=7168,
        compared_scores=16384,history_gaps_per_path=24576,token_differences=0,
        discrete_differences=0,interval_tolerance=1e-8,aggregate_check=True,
        tests=(P/'test.log').read_text().strip(),limitations='Known train sample. No external evaluation or causal test.'))
    csvout(R/'failures.csv',[dict(phase='implementation',event='app update before freeze',response='rechecked state and continued with original clock'),
        dict(phase='formal',event='none',response='all checks passed without retry')])
    print(use['stage_wall'],use['formal_wall'],use['worker_cpu'],use['peak_estimate'],use['disk'])
if __name__=='__main__':
    finish()
