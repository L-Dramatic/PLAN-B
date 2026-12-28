"""Release reviewed aggregate columns and phase receipts only."""
from common import *

def records(name):
    with (P/(name+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))

def export():
    lock()
    stages=lines(P/'process.jsonl')
    assert len(stages)==17 and stages[-1]['stage']=='score' and all(x['exit']==0 for x in stages)
    for i,item in enumerate(stages):
        assert item['previous']==(sig(stages[i-1]) if i else '')
        assert digest(P/(item['stage']+'.log'))==item['log_sha']
    names=['design','fits','scales','feeds','routing','blind','reference','main','analysis']
    for name in names:
        verify(name)
    files='folds fit blind gaps summary repeat paired guard transitions diagnostics decision components cross s8 joint rk'.split()
    for key in files:
        with (OUT/(key+'.csv')).open('xb') as out:
            out.write((P/(key+'.csv')).read_bytes())
    fields='path pair metric fold n total squares pp se lo hi lo_star hi_star constant'.split()
    csvout(OUT/'moments.csv',[{k:r[k] for k in fields} for r in records('paired')])
    marks=['lock.json','first.json','design.lock','fits.lock','scales.lock','blind.lock','opened.json','reference.lock','main.lock','analysis.lock']
    times={k:read(P/k)['at'] for k in marks}
    assert list(times.values())==sorted(times.values())
    fit=records('fit')
    blind=records('blind')
    gaps=records('gaps')
    def cost(table):
        return {arm:sum(float(x['seconds']) for x in table if x['model'].endswith(arm)) for arm in 'MX'}
    use=dict(start=read(P/'clock.json')['local'],as_of=now(),elapsed=elapsed(),stage_wall=sum(r['wall'] for r in stages),
         cpu=sum(r['cpu'] for r in stages),launcher_cpu=sum(r['launcher_cpu'] for r in stages),
         worker_peak=max(r['peak'] for r in stages),concurrent_upper_estimate=max(r['peak']+r['launcher_peak']+r['supervisor_peak'] for r in stages),
         private_bytes=sum(f.stat().st_size for f in P.rglob('*') if f.is_file()),fit=cost(fit),blind=cost(blind),
         gap='Metered stage workers. Preliminary manual toy tests, supervisor CPU, writing, export and Git excluded from worker totals.',
         charge=0,gpu=0,backbone=0,download_bytes=0,stages=stages)
    write(OUT/'resources.json',use)
    checks=dict(protocol=digest(OUT/'protocol.json'),times=times,seals={s:digest(P/(s+'.lock')) for s in names},
        scope='033 42/18, 035 37/15, 036 30/10 Git checks. 9 input byte hashes, 2 roots, 6 stage locks. No new source rows.',
        access={r['stage']:digest(P/(r['stage']+'.access')) for r in stages},restored=read(P/'restored.json'),
        fits=len(fit),max_grad=max(max(float(r[k]) for k in ['gradient','check_grad']) for r in fit),
        max_loss_diff=max(abs(float(r['objective'])-float(r['check_loss'])) for r in fit),
        max_grad_diff=max(float(r['grad_gap']) for r in fit),scales_native=True,
        score_count=sum(int(r['n']) for r in blind),gap_count=sum(int(r['n']) for r in gaps),
        score_error=max(float(r['error']) for r in blind),gap_error=max(float(r['error']) for r in gaps),
        near=sum(int(r['near']) for r in gaps),discrete_conflicts=0,interval_tolerance=1e-8,
        expected=dict(fits=8,scores=25672,gaps=22408,IF_edges=1777,IF_groups=160,T=151,near_length=421),
        verified='Direct differences, centered moments, strict bits, T and transitions agree. No raw-input audit from public tables.',
        trigger=int(records('decision')[0]['trigger']),blocked=False)
    write(OUT/'checks.json',checks)
    csvout(OUT/'failures.csv',[dict(stage='before freeze',issue='toy duplicate input accepted by route planner alone',
        action='added immediate rejection, preserved original, retested before decoding'),
        dict(stage='formal',issue='none',action='all stages completed once')])
    write(P/'export.lock',dict(at=now(),files={f.name:digest(f) for f in OUT.iterdir() if f.is_file()}))
    print({k:v for k,v in checks.items() if k not in ['access','seals']})
    print({k:v for k,v in use.items() if k!='stages'})

if __name__=='__main__':
    export()
