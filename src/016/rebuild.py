"""Recreate scored tables and screening solely from published 016 shards."""
import csv,io
from pathlib import Path
from itertools import product
from collections import Counter
from analysis16 import (FLAGS,TIES,METHODS,breakdown,direct,score_tables,counts,
                        enough,support,decision)


def encode(rows):
    s = io.StringIO(newline='')
    writer = csv.DictWriter(s,list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return s.getvalue().encode()


def prior(r):
    assert r['old_match']==1 and r['p0_den']>0 and 0<=r['p0_num']<=r['p0_den']
    m = max(Counter(r['h0']).values())
    assert r['m0']==m
    if not r['tie']:
        return '',''
    a,b = r['p0_num'],r['p0_den']
    lower = int(not r['yE'] and ((r['y0'] and m>r['u']) or 2*a==b))
    upper = int(not r['yE'] and a>0)
    assert 2*a<=b and lower<=r['yL']<=upper
    return lower,upper


def validate(rows,stage,scored=True):
    n = 40000 if stage=='D' else 12000
    cells = ['D'] if stage=='D' else ['H4','A4']
    assert len(rows)==n and set(x['cell'] for x in rows)==set(cells)
    assert len({(r['cell'],r['qid'],r['seed'],r['side']) for r in rows})==n
    assert len({r['qid'] for r in rows})==n//200
    for c in cells:
        for f in (range(5) if c=='D' else ['']):
            q = Counter(r['qid'] for r in rows if r['cell']==c and r['fold']==f)
            assert len(q)==(40 if c=='D' else 30) and set(q.values())=={200}
    for r in rows:
        h = r['h']
        assert r['seed'] in range(100) and r['side'] in ('A','B')
        assert len(h)==4 and h==''.join(str(list(dict.fromkeys(h)).index(i)) for i in h)
        assert 0<=r['u']<=3 and r['C4']>=0 and r['C4']%4==0
        assert r['tie']==int(h in TIES) and r['low']==int(r['C4']<32768)
        assert r['flag']==int(any(r[f] for f in FLAGS)) and r['matched']==1
        assert r['E']==0 and r['T']==r['tie']*r['low'] and r['R']==int(h=='0110')
        assert r['U']==('1/2' if r['tie'] else 0) and r['L']==r['tie']
        assert r['I'] in (0,r['tie']) and r['G']+r['S'] in (0,r['tie'])
        if scored:
            assert r['scored']==1 and r['yE'] in (0,1)
            if r['tie']:
                assert r['yL'] in (0,1) and r['yL']+r['yE']<=1 and r['common']==''
            else:
                assert r['yL']=='' and r['common']==r['yE']
            if stage=='D':
                assert prior(r)==(r['lower'],r['upper'])
    if stage=='D':
        assert sum(x['C4'] for x in rows)==1220875312
        assert [v['n'] for v in support(rows)]==[765,1105]
        if scored:
            assert sum(x['yE'] for x in rows)==29661
            for low,e,lo,hi in [(1,184,320,445),(0,473,210,440)]:
                t = [r for r in rows if r['tie'] and r['low']==low]
                assert [sum(x[j] for x in t) for j in ('yE','lower','upper')]==[e,lo,hi]


def build(stage,rows):
    validate(rows,stage)
    one = direct(rows)
    two = counts.compute(rows)
    assert one==two and len(one)==(209 if stage=='D' else 66)
    if stage=='D':
        k = one['all'][2]
        assert 17<=k['T']-k['HU']<=207 and one['fold3'][2]['T']<one['fold3'][2]['HU']
    out = score_tables(stage,rows,one)
    breakdown(stage,rows,one,out)
    out['support'] = [dict(stage=stage,**x) for x in support(rows)]
    return out


def blocks(stage):
    for prefix,b in product(['f'+str(k) for k in range(5)] if stage=='D' else ['H4','A4'],range(4)):
        yield prefix+'-b'+str(b)


def load(root,stage):
    rows = []
    for name in blocks(stage):
        with (root/'repeat'/(name+'.csv')).open(encoding='utf8',newline='') as f:
            part = [{k:v if not v or k in ('cell','qid','side','h','h0') or v=='1/2' else int(v)
                     for k,v in x.items()} for x in csv.DictReader(f)]
        assert len(part)==(2000 if stage=='D' else 1500)
        assert all(x['seed']//25==int(name[-1]) and (x['fold']==int(name[1]) if stage=='D'
                     else x['cell']==name[:2]) for x in part)
        rows.extend(part)
    return rows


def verify(root,stage):
    rows = load(root,stage)
    old = encode(rows)
    out = build(stage,rows)
    assert encode(rows)==old
    for k,v in out.items():
        assert encode(v)==(root/(stage+'_'+k+'.csv')).read_bytes(),k
    print(stage,'exact reconstruction',len(rows),len(out),'tables',out['decision'][0]['J_display'])
    return out['decision'][0]['passed']


if __name__=='__main__':
    assert __debug__
    root = Path('reports/016')
    if verify(root,'D'):
        with (root/'V_support.csv').open(encoding='utf8') as f:
            table = [dict(n=int(x['n']),questions=int(x['questions'])) for x in csv.DictReader(f)]
        if enough(table):
            print('V passed',verify(root,'V'))
        else:
            print('V support insufficient, no scores')
    else:
        assert not list(root.glob('V_*.csv')) and len(list((root/'repeat').glob('*.csv')))==20
        print('D stopped. V unopened.')
