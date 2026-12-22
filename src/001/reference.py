"""自算结果锁定后，只读取指定对账字段。"""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
from datetime import datetime, timezone, timedelta

P = Path('.private/001')
R = Path('reports/001')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    lock = json.loads((P/'locked.json').read_bytes())
    cfg = json.loads((R/'protocol.json').read_bytes())
    if sha(R/'protocol.json') != lock['protocol'] or any(
            sha(P/k) != v for k,v in lock['files'].items()):
        raise ValueError('missing or changed locked outputs')
    if sha(Path(__file__)) != cfg['frozen']['src/001/reference.py']:
        raise ValueError('reference implementation changed')
    z = P/'prefix-consistency-data.zip'
    if sha(z)!=cfg['zip_sha256']:
        raise ValueError('zip changed')
    path = P/'wmv_result.json'
    with ZipFile(z) as archive, path.open('xb') as f:
        f.write(archive.read(cfg['members']['reference']))
    obj = json.loads(path.read_bytes())
    meta = {k:obj.get('meta',{}).get(k) for k in cfg['meta']}
    token = obj.get('token_budget',{})
    out = {'meta':meta, 'sha256':sha(path), 'entries':{},
           'opened_after_lock':datetime.now(timezone(timedelta(hours=8))).isoformat()}
    for name in ['standard_mv','prefix_linear','prefix_cubic']:
        group = token.get('shared_methods',{}) if name=='standard_mv' else \
            token.get('conditions',{}).get('rm25pct_full_x1',{}).get('methods',{})
        hits = [e for e in group.get(name,{}).get('entries',[]) if e.get('token_point')==250000]
        out['entries'][name] = {k:hits[0].get(k) if len(hits)==1 else None
                                for k in ('acc','ci','mean_tokens','n_samples')}
    with (P/'reference.json').open('x') as f:
        json.dump(out,f,indent=2)
    print(out)


if __name__=='__main__':
    main()
