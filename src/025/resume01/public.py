"""Run with python -B src/025/resume01/public.py in a public-only checkout."""
import csv
from offline import *

def verify_public():
    start=time.monotonic()
    from verify_stop import main as stop
    stop()
    protocol=get(R/'protocol.json')
    for f,d in protocol['version'].items():
        if f.startswith(('src/025/resume01/','tests/025/resume01/')):
            assert sha(Path(f).read_bytes())==d
    for f,d in get(R/'delivery_manifest.json')['files'].items():
        assert Path(f).resolve()==ROOT/f and sha(Path(f).read_bytes())==d
    evidence=get(R/'inputs.json')
    assert evidence['freeze']==sha((R/'protocol.json').read_bytes())
    local,imp=protocol['cache'],protocol['offline_import']
    assert set(local)=={x['path'] for x in get(OLD/'inputs.json')['files'] if x['status']=='verified'}
    assert len(local)==11 and len(imp)==7 and set(local).isdisjoint(imp)
    assert source.whitelist()==prior['whitelist']
    seen=set()
    for row in evidence['events']:
        assert row['time']>protocol['at']
        f=row['file']
        if row['action'] in ('cache_verified','import_verified'):
            assert f not in seen
            expect=(local if row['action']=='cache_verified' else imp)[f]
            assert all(row[k]==val for k,val in expect.items())
            for k in ('blob','sha256','size'):
                if k in prior['whitelist'][f]:
                    assert row[k]==prior['whitelist'][f][k]
            seen.add(f)
    assert seen==set(prior['whitelist'])
    files=get(R/'manifest.json')
    assert set(files)=={x.name for x in R.glob('*.csv')}
    tables={}
    for name,meta in files.items():
        assert sha((R/name).read_bytes())==meta['sha256']
        with (R/name).open(encoding='utf8',newline='') as fp:
            tables[Path(name).stem]=list(csv.DictReader(fp))
        assert len(tables[Path(name).stem])==meta['rows']
    s=tables['summary']
    assert [r['student'] for r in s]==source.ST+['macro']
    ds=[]
    for i,r in enumerate(s):
        n=int(float(r['n']))
        assert n==(1319 if i<4 else 5276)
        for k in (1,2,4,8):
            rebuild.check(r['delta'+str(k)],float(r['T'+str(k)])-float(r['R'+str(k)]))
        rebuild.check(r['delta1'],100*(float(r['correct_T'])-float(r['correct_R']))/(8*n))
        rebuild.check(r['delta8'],100*(float(r['covered_T'])-float(r['covered_R']))/n)
        rebuild.check(r['D'],float(r['B8'])-float(r['delta8']))
        rebuild.check(r['D_pair'],float(r['pair_B8'])-float(r['delta8']))
        if i<4:
            ds.append(float(r['D']))
    for key in ('D','D_pair','delta1','delta2','delta4','delta8','B8'):
        rebuild.check(s[-1][key],sum(float(r[key]) for r in s[:4])/4)
    for j,r in enumerate(s[:4]):
        rebuild.check(r['omit_D'],(sum(ds)-ds[j])/3)
    dec,=tables['decision']
    ci,=[r for r in tables['intervals'] if r['student']=='macro' and r['metric']=='D']
    for k in ('lower','upper'):
        rebuild.check(dec[k],ci[k])
    pair=float(s[-1]['D_pair'])
    assert int(dec['stage'])==rebuild.verdict(np.array(ds),pair,float(ci['lower']))
    print('Aggregate consistency only, no raw refit or interval reconstruction. Stage',dec['stage'])
    assert not net
    print('Receipt checks seconds',time.monotonic()-start)

if __name__=='__main__':
    verify_public()
