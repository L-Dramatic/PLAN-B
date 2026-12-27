"""Single historical reproduction. No allocations imported."""
from common import *
import random

def run():
    guard('allocate')
    ev=fence(RAW,A[:-1])
    save(P/'history.start.json',dict(at=now()))
    visits=defaultdict(set)
    positive=defaultdict(list)
    for name in A[:-1]:
        for r in rows(RAW/name):
            q=r.get('question_key') or r['input']
            visits[q].add(int(r['step']))
            if r['score']==1:
                positive[q].append(r)
    rng=random.Random(42)
    selected=[rng.choice(group) for group in positive.values()]
    rng.shuffle(selected)
    h=hashlib.sha256()
    size=0
    for r in selected:
        b=(json.dumps(r,ensure_ascii=True)+'\n').encode('utf8')
        size+=len(b)
        h.update(b)
    restored=(len(selected),size,h.hexdigest())==(10897,25618218,'a40de2cfe4fdd3f07c25c33b3a8c4a19e61c75ec64177ee3ac8c5a2148abe5ed')
    rec=dict(restored=int(restored),rows=len(selected),bytes=size,sha256=h.hexdigest(),n=NA,hits=NA,rate=NA,expectation=NA)
    if restored:
        got={r.get('question_key') or r['input']:int(r['step']) for r in selected}
        multi={q:max(visits[q]) for q in positive if len(visits[q])>1}
        assert len(multi)==2859
        hit=sum(got[q]==step for q,step in multi.items())
        exp=sum(F(sum(int(r['step'])==s for r in positive[q]),len(positive[q])) for q,s in multi.items())
        rec.update(n=len(multi),hits=hit,rate=F(100*hit,len(multi)),expectation=100*exp/len(multi))
    csvout(R/'anchors.csv',[rec])
    save(P/'history.json',dict(record=rec,opens=ev,anchor=sha(R/'anchors.csv')))
    assert set(ev)==set(A[:-1])
    lock('A',['history.start.json','history.json'],'allocate')
    print(rec,read(P/'A.json')['support'])
