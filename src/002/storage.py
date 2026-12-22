"""002 文件与锁定清单。只读 001，不记录额外续答的答案。"""
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import stat

P = Path('.private/002')
OLD = Path('.private/001')
ZIP = OLD/'prefix-consistency-data.zip'
R = Path('reports/002')
D = Path('reports/001')
ROOT = 'data-self-judge/gpt-oss-20b_aime2025_jsonl/'


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def sha(p):
    return digest(p.read_bytes())


def read(p):
    return json.loads(p.read_bytes())


def save(p, obj):
    with p.open('x', encoding='utf8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def frozen():
    cfg = read(R/'protocol.json')
    require(sha(R/'protocol.json') == sha(P/'snapshot/protocol.json'), 'protocol differs')
    for name, h in cfg['frozen'].items():
        require(sha(Path(name)) == h, 'code or task differs')
    require(sha(ZIP) == cfg['zip_sha256'], 'ZIP hash')
    for name,h in cfg['prior'].items():
        require(sha(D/name)==h,'prior public evidence changed')
    return cfg


def lock(step, names, command):
    file = P/(step+'.lock.json')
    immutable = [P/n for n in names]
    save(file, dict(time=now(), command=command, protocol=sha(R/'protocol.json'),
                    files={p.name:sha(p) for p in immutable}))
    for p in [file,*immutable]:
        p.chmod(stat.S_IREAD)


def validate(step):
    data = read(P/(step+'.lock.json'))
    require(data['protocol']==sha(R/'protocol.json'), 'lock protocol mismatch')
    for k,h in data['files'].items():
        require(sha(P/k)==h,'evidence changed')
    return data
