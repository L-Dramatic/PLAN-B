"""Post-stop delivery check only. Does not read upstream files or estimate effects."""
from pathlib import Path
import csv,json,hashlib,collections
from datetime import datetime

root=Path('reports/025')
def info(f):
    return json.loads((root/f).read_bytes())

def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

def main():
    assert __debug__
    p=info('protocol.json')
    for f,h in p['frozen'].items():
        assert digest(Path(f))==h
    record=info('inputs.json')
    assert digest(root/'protocol.json')==record['protocol']
    allowed=p['whitelist']
    assert len(allowed)==18 and p['tests']['passed'] and p['tests']['at']<p['at']
    ev=record['events']
    assert [x['at'] for x in ev]==sorted(x['at'] for x in ev)
    seen={}
    count=collections.Counter()
    requests={}
    charged=hits=0
    for e in ev:
        f=e['file']
        action=e['action']
        if action=='reject':
            assert e['at']<p['at']
            continue
        assert f in allowed
        if f.endswith('.gz'):
            assert e['at']>p['at']
        if action=='start':
            count[f]+=1
            assert e['attempt']==count[f]<=2 and f not in seen and f not in requests
            assert e['host']==['raw.githubusercontent.com','api.github.com'][count[f]-1]
            requests[f]=True
        elif action in ('response','failure'):
            assert requests.pop(f)
            charged+=e['bytes']
            if action=='response':
                assert e['status']==200
                seen[f]=(e['sha256'],e['bytes'])
        elif action in ('cache-ok','verified'):
            assert seen[f]==(e['sha256'],e['size'])
            for k in ('size','sha256','blob'):
                if k in allowed[f]:
                    assert e[k]==allowed[f][k]
        else:
            assert action=='cache-open' and f in seen
            hits+=1
    assert not requests and charged==info('resources.json')['body_bytes']<=8388608
    assert len(seen)==11 and sum(count.values())==14 and hits==42
    assert set(seen)=={e['file'] for e in ev if e['action']=='verified'}
    bad,=[f for f in count if f not in seen]
    assert allowed[bad]['group']=='R' and allowed[bad]['student']==p['students'][0]
    assert [e['status'] for e in ev if e['file']==bad and e['action']=='failure']==[503,403]
    assert count[bad]==2 and ev[-1]['file']==bad and ev[-1]['action']=='failure'
    assert len(set(allowed)-set(count))==6
    assert (datetime.fromisoformat(ev[-1]['at'])-datetime.fromisoformat(p['start'])).total_seconds()<=10800
    for f,h in info('manifest.json')['files'].items():
        assert digest(Path(f))==h
    with (root/'decision.csv').open(encoding='utf8') as fp:
        row,=csv.DictReader(fp)
    assert row['stage']=='1' and all(row[k]=='NA' for k in ['D','lower','upper','D_pair'])
    assert not (root/'paired_counts.csv').exists()
    print('Verified stage 1: 11 verified, 1 exhausted, 6 unopened;',charged,'bytes; no effect estimate.')

if __name__=='__main__':
    main()
