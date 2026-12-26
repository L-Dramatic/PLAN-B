"""Two separate passes without labels. Resolve all support decisions together."""
import gzip
from lock16 import *
from first import run
from second import audit
from analysis16 import FLAGS,support,enough
from rebuild import blocks,validate,encode


def inputs(stage):
    for cell in (['D'] if stage=='D' else ['H4','A4']):
        data = read(P/(cell+'.features'))
        perm = (P/(cell+'.order')).read_bytes()
        for name in blocks(stage):
            if stage=='V' and not name.startswith(cell):
                continue
            b = int(name[-1])
            selected = sorted((x[0],j) for j,x in enumerate(data) if stage=='V' or x[1]==int(name[1]))
            for seed in range(b*25,b*25+25):
                for side in ['A','B']:
                    for q,j in selected:
                        _,fold,a,d = data[j]
                        off = (seed*len(data)+j)*128+32*(side=='B')
                        idx = perm[off:off+32]
                        def start(i):
                            pos = idx[i]
                            return d[pos],lambda:a[pos]
                        yield dict(cell=cell,qid=q,fold=fold,seed=seed,side=side),start


def blind(stage):
    guard(stage+'_bind')
    f = P/(stage+'.events.gz')
    with gzip.open(f,'xt',encoding='utf8',compresslevel=2) as stream:
        for tag,start in inputs(stage):
            a = run(start)
            stream.write(json.dumps([tag,a],ensure_ascii=False,separators=(',',':'))+'\n')
    seal(stage+'_blind',[f],stage+'_bind')
    guard(stage+'_blind')
    rows = []
    total = 0
    with gzip.open(f,'rt',encoding='utf8') as stream:
        for line,(tag,start) in zip(stream,inputs(stage),strict=True):
            key,a = json.loads(line)
            b = audit(start)
            if key!=tag or a!=b:
                save(P/'event_conflict.json',[key,tag,a,b])
                raise ValueError('independent event mismatch')
            s = a['state']
            total += len(a['events'])
            rows.append(dict(**tag,**s,tie=int(a['l'] is not None),low=int(s['C4']<32768),
                             flag=int(any(s[k] for k in FLAGS)),matched=1))
    validate(rows,stage,False)
    table = support(rows)
    out = P/(stage+'_blind.json')
    save(out,dict(rows=len(rows),events=total,support=table,eligible=stage=='D' or enough(table)))
    receipt = P/(stage+'_rows.json')
    save(receipt,rows)
    seal(stage+'_checked',[receipt,out],stage+'_blind')
    if stage=='V' and not enough(table):
        b = encode([dict(stage='V',**z) for z in table])
        put(P/'V_support.csv',b)
        put(R/'V_support.csv',b)
        seal('V_insufficient',[P/'V_support.csv'],'V_checked')
    print(table)


if __name__=='__main__':
    blind(sys.argv[1])
