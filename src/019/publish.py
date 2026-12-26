from common import *
from rebuild import summary,serialize,CELLS


def publish():
    guard('verified')
    rows = load('scores.bin')[1]
    data = load('pairs.bin')[0]
    alt = read(P/'verified.json')
    materials = []
    for c in CELLS:
        ts = [data[r['qid']]['triple'] for r in rows if r['cell']==c and r['triple']]
        materials.append(dict(cell=c,N3=len(ts),SE=sum(t[4] for t in ts),SL=sum(t[5] for t in ts),SA=sum(t[6] for t in ts)))
    out = summary(rows,materials)
    d = out['decision'][0]
    assert all(d[k]==v for k,v in alt['material'].items()) and d['ready']==alt['ready']
    assert d['verdict']==alt['verdict'] and str(d['J'])==str(alt['J'])
    assert all(str(r['dropJ'])==str(alt['drops'][r['cell']]) for r in out['cells'])
    assert d['both']==alt['counts']['balanced']
    flow = dict(E_shards=64,L_shards=64,E_groups=16384,L_groups=16384,**read(P/'flow.json'))
    flow.update({r['stage']:r['n'] for r in out['attrition']})
    assert flow['eligible']==len(rows)
    out.update(materials=materials,ledger=rows,flow=[dict(stage=k,n=v) for k,v in flow.items()])
    files = []
    for k,v in out.items():
        name = k+'.csv'
        b = serialize(v) if v else b'qid\n'
        put(P/name,b)
        put(R/name,b)
        files.append(name)
    lock('public',files,'verified')


if __name__=='__main__':
    publish()
