"""Post-seal CSV formatting only. No archive access. Default checks existing files."""
import csv, hashlib, json, sys
from fractions import Fraction
from collections import Counter
from public_rows import arrays,ALL,expect
from rebuild import ROOT,encode,moments


def run(write=False):
    output = ROOT/'paired'
    if write:
        output.mkdir()
    with (ROOT/'sensitivity.csv').open(encoding='utf8') as f:
        totals = {(r['model'],r['qid'],r['rule'],r['metric']):r for r in csv.DictReader(f)
                  if r['regime']=='delta' and r['qid']!='ALL'}
    manifest = []
    for model in ('M14','G20'):
        for part in (1,2,3):
            accum = {}
            for block in (1,2,3,4):
                batch = {}
                for reg in ('WR','NR'):
                    source = ROOT/'repeat'/f'{model}-{reg}-b{block}-p{part}.csv'
                    with source.open(encoding='utf8') as f:
                        batch[reg] = [{k:(Fraction(v) if k.endswith('_U') else int(v)
                            if k.endswith(('_top','_F')) else v) for k,v in row.items()
                            if k in ('model','qid','trial','block') or k.endswith(('_U','_top','_F'))}
                            for row in csv.DictReader(f)]
                scale,data = arrays(batch)
                rows = []
                for i,(wr,nr) in enumerate(zip(batch['WR'],batch['NR'],strict=True)):
                    key = {k:wr[k] for k in ['model','qid','trial','block']}
                    expect(all(nr[k]==v for k,v in key.items()))
                    for rule in 'UF':
                        for k in ALL:
                            value = Fraction(data['delta',rule][k][i],scale)
                            key[rule+'_'+k] = value
                            accum.setdefault((model,wr['qid'],rule,k),Counter())[value] += 1
                    rows.append(key)
                blob = encode(rows)
                file = output/f'{model}-b{block}-p{part}.csv'
                if write:
                    with file.open('xb') as f:
                        f.write(blob)
                expect(file.read_bytes().replace(b'\r\n',b'\n')==blob and len(rows)==5000)
                manifest.append(dict(file=file.name,bytes=len(blob),rows=len(rows),
                                     sha256=hashlib.sha256(blob).hexdigest()))
            for key,h in accum.items():
                r = totals.pop(key)
                expect(moments(h)==[Fraction(r[k]) for k in 'n up down positive negative total squares'.split()])
    expect(not totals)
    details = dict(post_seal_format=True,source='repeat WR and NR, frozen public_rows.arrays delta columns',
                   checked_question_metrics=1200,shards=manifest)
    path = output/'manifest.json'
    if write:
        with path.open('x',encoding='utf8',newline='\n') as f:
            json.dump(details,f,indent=2)
            f.write('\n')
    expect(json.loads(path.read_bytes())==details)
    print('paired',len(manifest),'files, 120000 keys, 1200 question metrics OK')


if __name__=='__main__':
    run(sys.argv[1:]==['--export'])
