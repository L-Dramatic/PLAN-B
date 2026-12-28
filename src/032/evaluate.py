"""Restore conditions only after the anonymous output and the map audit are sealed."""
from common import *
from metrics import main_record,aggregate,flag,METRICS
from independent import reconstruct,audit
import struct,math

def analyze(scores,maps):
    primary=[]
    secondary=[]
    totals=[0,0]
    for i,m in enumerate(maps):
        if i%2==0:
            primary.append([])
            secondary.append([])
        assert m['group']==maps[i^1]['group']
        shuffled=scores[16*i:16*i+16]
        direct=[None]*16
        for position,slot in enumerate(m['order']):
            direct[slot]=shuffled[position]
        agree=[shuffled[j] for j in m['inverse']]
        assert direct==agree and len(direct)==16
        one=dict(key=m['key'],group=m['group'],lengths=m['answer'])
        two=one.copy()
        for j,k in enumerate('RP'):
            a=main_record(direct[8*j:8*j+8])
            b=reconstruct(agree[8*j:8*j+8])
            assert a==b
            one[k]=a
            two[k]=b
            totals[j]+=m['total'][j]
        primary[-1].append(one)
        secondary[-1].append(two)
    tables=aggregate(primary)
    err=audit(secondary,tables)
    return primary,secondary,tables,err,totals

def evaluate():
    lock()
    for key in ('verified','sample','forward','anonymous'):
        verify(key)
    write(P/'restore.json',dict(at=now()))
    maps=read(P/'mapping.json')
    assert len(maps)==1024
    raw=[json.loads(line) for line in (P/'scores.jsonl').read_bytes().splitlines()]
    scores=[r['logit'] for r in raw]
    assert len(scores)==16384
    for h in scores:
        x=float.fromhex(h)
        assert math.isfinite(x) and struct.unpack('f',struct.pack('f',x))[0]==x
    primary,secondary,tables,err,totals=analyze(scores,maps)
    assert sum(totals)==sum(q['tokens'] for q in raw)
    write(P/'primary.json',primary)
    write(P/'secondary.json',secondary)
    write(P/'group_stats.json',[dict(key=g[0]['group'],**{
        k:sum(flag(q['R'],k)-flag(q['P'],k) for q in g) for k in METRICS}) for g in primary])
    write(P/'examples.json',{s:[q['key'] for g in primary for q in g if q['R']['state']==s] for s in 'HWXF'})
    assert all(sum(maps[i]['context'][j])+sum(maps[i+1]['context'][j])==
                sum(maps[i]['context'][1-j])+sum(maps[i+1]['context'][1-j])
                for i in range(0,1024,2) for j in (0,1))
    context=[sum(sum(m['context'][j]) for m in maps) for j in (0,1)]
    assert context[0]==context[1]
    check=dict(at=now(),execution_ok=True,max_SE_interval_error=err,exact_equal=2048,groups=512,
               tokens_RP=totals,context_tokens_RP=context,total_delta=totals[0]-totals[1],
               different_totals=sum(m['diff']!=0 for m in maps),
               input_delta_abs_sum=sum(abs(m['diff']) for m in maps))
    write(P/'audit.json',check)
    for name,rows in tables.items():
        csvout(P/(name+'.csv'),rows)
    seal('results',[name+'.csv' for name in tables]+['primary.json','secondary.json','group_stats.json','examples.json','audit.json'])
    print('audit PASS',check,tables['decision'],flush=True)

if __name__=='__main__':
    meter('evaluate',evaluate)
