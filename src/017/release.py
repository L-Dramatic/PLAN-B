"""Strict list of derived tables after isolated public reconstruction."""
from ledger import *
from export17 import verify


if __name__=='__main__':
    guard('transfer')
    n = verify(P/'public')
    save(P/'review.json',dict(tables=n,score_rows=60*274,verified=True))
    seal('rebuild',[P/'review.json'],'transfer')
    expected = set('patterns parameters winners questions scores marked transfer decision selection source_scores leave_one_out by_question concentration gold change pattern loss budget examples'.split())
    files = sorted((P/'public').glob('*.csv'))
    assert {f.stem for f in files}==expected
    manifest = []
    for f in files:
        b = f.read_bytes()
        put(R/f.name,b)
        assert digest(f)==digest(R/f.name)
        manifest.append(dict(file=f.name,rows=len(b.splitlines())-1,bytes=len(b),sha256=digest(f)))
    save(P/'manifest.json',manifest)
    seal('release',[P/'manifest.json'],'rebuild')
