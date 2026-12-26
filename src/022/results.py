"""Only after four official anchors and all occurrence checks have been locked."""
from common import *
import metrics,rebuild

def comparisons(act,qid,a,cache):
    for q in sorted((q for q in act if act[q]['V']),key=qid.get):
        t=act[q]
        row=dict(qid=qid[q],both=int(t['both']),cell=t.get('cell',NA),group=t.get('group',NA),
             bin=t.get('bin',NA),local=t.get('local',NA),same=int(t.get('same',False)),**t['rules'])
        for (values,win,_),student in zip(cache,STUDENTS,strict=True):
            best=win[q]
            r=dict(row,student=student)
            for key in 'EL':
                i=t[key.lower()]
                if i is None:
                    r.update({key+f:NA for f in ['hit','strict','exact','near','loss']})
                else:
                    loss=values[best]-values[i]
                    assert loss>=0
                    r.update({key+'hit':int(a[i][3]==a[best][3]),key+'strict':int(i==best),
                        key+'exact':int(values[best]==values[i]),key+'near':int(loss<=.005),key+'loss':loss})
            r['diff']=values[t['l']]-values[t['e']] if t['both'] else NA
            yield r

def pack(lines):
    mapping={}
    for r in lines:
        key=r['qid']
        if key not in mapping:
            mapping[key]=dict(r,details=[])
        mapping[key]['details'].append(r)
    return list(mapping.values())

if __name__=='__main__':
    guard('aligned3')
    a,pool,prompts,byid=load('candidates.bin')
    t,qid,digest,win=load('actions.bin')
    cache=[load('aligned'+str(j)+'.bin') for j in range(4)]
    lines=list(comparisons(t,qid,a,cache))
    del a,pool,cache,prompts,byid,digest,t,win,qid
    rows=pack(lines)
    assert len(rows)==read(P/'support.json')['Vplus']
    out=metrics.compute(rows)
    for k,v in dict(repeat=lines,**out).items():
        csvout(P/(k+'.csv'),v)
    names=sorted(p.name for p in P.glob('*.csv'))
    for name in names:
        put(R/name,(P/name).read_bytes())
    save(R/'manifest.json',{name:dict(rows=len((R/name).read_bytes().splitlines())-1,bytes=(R/name).stat().st_size,sha256=sha(R/name)) for name in names})
    rebuild.audit()
    lock('result',names,'aligned3')
