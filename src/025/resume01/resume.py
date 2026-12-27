"""Invoke freeze and then execute in separate offline processes under python -B."""
from offline import *

def freeze():
    elapsed=check_time()
    tests=get(P/'test.json')
    assert tests['version']==version() and tests['ok']
    assert not list(R.glob('*.csv')) and not (P/'access.jsonl').exists()
    local,imp=spec()
    start=get(P/'start.json')
    interval=(dt.datetime.fromisoformat(start['start'])-dt.datetime.fromisoformat(start['prior_stop'])).total_seconds()
    obj=dict(round='025 resume01',start=start['start'],base=start['base'],previous='0841c008d913a260b8fa22511e08b19b84079293',
        previous_stage=1,old_sha256=sha((OLD/'protocol.json').read_bytes()),original_task=prior['frozen']['reports/025/TASK.md'],
        version=version(),at=source.now(),seconds_at_freeze=elapsed,prior_seconds=start['prior'],gap_seconds=interval,
        clock='monotonic anchored to first status second, no deductions during resume',limit=10399,
        legacy_tests=prior['tests']['tests'],tests=tests,revision=source.REV,cache=local,offline_import=imp,package=BOX,
        network='No upstream requests. Audit hook blocks socket and child process events. Only project Git outside.',
        history='Gemma T verified in original attempt. Marginals previously seen. No prior paired decision.',
        publications='Researcher restriction: only irreversible aggregates, original code and provenance. Full reconstruction private. Release limited independently of scientific stage.',
        unchanged={k:prior[k] for k in ['students','arms','scope','evaluation','join','estimand','reference','main',
                   'sensitivity','bootstrap','tolerance','limits','gates']},prior_http=619503,new_experiment_http_allowed=0)
    put(R/'protocol.json',obj)
    digest=sha((R/'protocol.json').read_bytes())
    put(P/'lock.json',dict(sha256=digest))
    print(obj['at'],digest)

def event(action,f,**kwargs):
    e=dict(action=action,file=f,time=source.now(),seconds=check_time(),**kwargs)
    with (P/'access.jsonl').open('a',encoding='utf8') as out:
        print(json.dumps(e),file=out,flush=True)

def execute(path):
    t=check_time()
    h=sha((R/'protocol.json').read_bytes())
    locked=get(P/'lock.json')['sha256']==h
    protocol=get(R/'protocol.json')
    assert locked and protocol['version']==version() and protocol['at']<source.now()
    assert not (P/'access.jsonl').exists() and path.name=='plan-b_025_offline_inputs.zip'
    output(FULL)
    local,imp=spec()
    assert local==protocol['cache'] and imp==protocol['offline_import']
    root=P.parent/'raw'
    assert root.resolve()==ROOT/root
    data=load_all(root,path,local,imp,BOX,event,locked)
    print('Verified 11 + 7',source.now(),flush=True)
    tables,check=compute(data,event)
    assert not net
    original()
    save_tables(tables,FULL)
    ev=[json.loads(line) for line in (P/'access.jsonl').read_text().splitlines()]
    assert Counter(x['action'] for x in ev)==dict(cache_open=11,cache_verified=11,import_open=7,import_verified=7,
                                              package_open=1,package_verified=1,memory_read=27)
    put(R/'inputs.json',dict(freeze=h,revision=source.REV,source='11 previous verified files and 7 separately supplied originals',
                            import_method='in-memory only, exact names, stored, CRC, size and SHA verified',events=ev))
    end=check_time()
    put(P/'results.json',dict(verification=check,elapsed=end,wall=end-t,cpu=time.process_time(),
                                peak=run.peak(),at=source.now(),denied_network_or_process=net))
    print(check)

if __name__=='__main__':
    if sys.argv[1:]==['freeze']:
        freeze()
    elif len(sys.argv)==3 and sys.argv[1]=='execute':
        execute(Path(sys.argv[2]))
    else:
        raise SystemExit('freeze | execute <offline package>')
