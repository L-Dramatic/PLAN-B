"""026 only. Freeze after tests; execute once. No data fallbacks."""
from base import *
import selection as s
import stats as a
import independent as b

def freeze():
    budget()
    assert (P.resolve(),R.resolve())==(ROOT/P,ROOT/R)
    assert not (P/'access.jsonl').exists()
    tests=get(P/'tests.json')
    assert tests['ok'] and tests['version']==snapshot()
    net=events()
    assert sum(e.get('bytes',0) for e in net)<=32<<20
    inputs=parts()
    digest=tokenizer_meta()
    dump(R/'inputs.json',dict(revision='dfc397923191a0ec3813b0feec74d94709a1619c',parent_sha256=PRIOR,
         source='vashistht/rollout-reuse math/t1/rollouts only. Read-only local shards. No original text released.',
         teacher_code_reference='2bd66456403a55e5d8b2ea4e18717fd064142aaa',tokenizer=digest,files=inputs,network=net))
    protocol=dict(round='026 v1.0',base=BASE,prior='3e970409ccf58c65a226462415e398f6ec21f6c2',
        start='2026-12-28T02:12:40.937880+08:00',at=now(),seconds=elapsed(),tests=tests,frozen=snapshot(),
        inputs=inputs,tokenizer=digest,inputs_sha256=sha((R/'inputs.json').read_bytes()),
        scope='T1 positive and negative rows. Mixed questions only. Visibility diagnostic, no model calls.',
        order='Numeric shard then physical line. Group by question_key or input. Preserve multiplicity. First non-null finite teacher mean.',
        T='By descending teacher score, ascending step and line. File sorted by descending positive rate then input, Random(43).shuffle.',
        R42='Mixed keys by first appearance. Random(42) choice positive then negative then shuffle using same stream.',
        U='Product of two empirical uniform row distributions at each question. No Monte Carlo. S restricts each side to its own top step.',
        formula='p=min(768,prompt tokens)>0, c=answer tokens, u=c+1 even after EOS. Encode separately, no specials, template, trim or padding. r=min(p,max(0,L-u)).',
        estimand='100 mean over 10378 questions of T minus U indicator/expectation FZ + ZF. F r=p, Z r=0, P otherwise. keep_end L=2048.',
        diagnostics='Full grids, both hybrid arms, side contributions, signs, S, lengths, same pair at 4096 T/U, 2048 keep_start answer loss and EOS only; both F feasible highest F else T.',
        quantiles='Inverse weighted empirical CDF at 25,50,75,90,95,99%; equal question weight, within-side uniform for U and S. Repair rank change fixed minus T; report all and changed.',
        bootstrap='UTF-8 ascending raw question key. PCG64 26026 int64, 10000 times n=10378 whole questions. Order statistics 250,9750 one based.',
        gates=['1 invalid execution','2 T<10% or delta<5 pp','3 lower<=0 or T<=S','4 T4096>T/2','5 removed>=95%','6 internal only'],
        checks='Independent parser and order; first 256 under both orders and boundaries single vs batch, explicit token class slicing, pair enumeration, resampling via weights. Counts exact, pp within 1e-8.',
        budget=dict(CNY=0,CPU=4,numeric_threads=1,RAM_GiB=8,disk_GiB=2,http_bytes=33554432,seconds=10800,reserve=900),
        release='Aggregate only. Private per-question/row, exceptions, draws and artifacts. Original assignment sections 1-8 and appendix binding.')
    dump(R/'protocol.json',protocol)
    dump(P/'lock.json',dict(sha256=sha((R/'protocol.json').read_bytes())))
    print(protocol['at'],get(P/'lock.json'))

def execute():
    lock()
    start=elapsed()
    assert not (P/'access.jsonl').exists()
    mixed,text,facts=s.scan(chunks('scan'),True)
    ranked,choices,orders=s.choose(mixed,text)
    print('pool checks passed',facts,round(elapsed()),flush=True)
    prompts,lens,digest=s.encode(mixed,text,choices,orders)
    print('processed',len(lens),'answers',digest,flush=True)
    rec,details=a.calculate(mixed,ranked,choices,prompts,lens)
    summary,diag=a.aggregate(rec,details)
    low,high,draws,idx=a.bootstrap(rec)
    budget()
    print('main aggregation complete, checking independently',peak(),round(elapsed()),flush=True)
    values,rates,verify=b.check_raw(prompts,lens,choices,orders,rec,summary)
    assert all(facts[k]==verify[k] for k in ('duplicate_pos','duplicate_neg'))
    point=100*math.fsum(values)/N
    lo,hi,error=b.verify_boot(values,draws,idx)
    verdict=a.decision(summary,low,high)
    assert abs(lo-low)<=1e-8 and abs(hi-high)<=1e-8 and abs(point-verdict['delta'])<=1e-8
    assert verdict['stage']==b.decide(rates,lo)
    budget()
    for key,rows in [('summary',summary),('diagnostics',diag),('decision',[verdict])]:
        csvwrite(P/(key+'.csv'),rows)
    # Private example index refers to full ordered questions, never exported.
    def examples(z):
        cells=z['grid']['T']
        return [label for label,flag in [
            ('both_Z',cells['ZZ']),('partial',any(cells[k] for k in CELLS if 'P' in k)),
            ('T_lower',z['delta_num']<0),('T_higher',z['delta_num']>0),('unrepaired',z['grid']['fix']['event']),
            ('FZ',cells['FZ']),('ZF',cells['ZF'])] if flag]
    dump(P/'examples.json',[dict(q=z['q'],labels=examples(z)) for z in rec if examples(z)])
    ev=[json.loads(line) for line in (P/'access.jsonl').read_text().splitlines()]
    for phase in ['scan','encode','independent']:
        selected=[e for e in ev if e['phase']==phase and e['action']=='verified']
        assert [(z['step'],z['digest']) for z in selected]==[(i+1,x['actual']) for i,x in enumerate(parts())]
    result=dict(first_read=ev[0]['at'],finished=now(),wall=elapsed()-start,active=elapsed(),cpu=time.process_time(),
                peak_bytes=peak(),inputs=facts,author=digest,independent=verify,point=point,
                lower=lo,upper=hi,draw_error=error,decision=verdict,reads=len(ev)//2)
    dump(P/'result.json',result)
    print(result)

if __name__=='__main__':
    disable_network()
    assert sys.version_info>=(3,11) and os.getenv('OPENBLAS_NUM_THREADS')=='1'
    try:
        {'freeze':freeze,'execute':execute}[sys.argv[1]]()
    except Exception as exc:
        log('failures.jsonl',stage=sys.argv[1],exception=type(exc).__name__,seconds=elapsed())
        raise
