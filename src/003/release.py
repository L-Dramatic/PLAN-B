"""Release only anonymous sufficient statistics after independent agreement."""
from store import P,R,read,guard,now,seal,save,sha,check,table
from fractions import Fraction as Q
import json
import re
from rebuild import build,encode


def release():
    guard('independent')
    guard('main')
    guard('audit')
    data = []
    with (P/'main.jsonl').open(encoding='utf8') as f:
        for line in f:
            row = json.loads(line)['row']
            check(re.fullmatch('[a-f0-9]{16}',row['qid']),'anonymous key')
            for k,v in row.items():
                if k not in ('case','qid','category','H_type') and v!='NA':
                    Q(v)
            check(row['case'] in ['G','H','both_ok','wrong_same','wrong_diff','none'] and
                  row['category'] in ['G','H','unchanged','wrong_diff'] and
                  row['H_type'] in ['other','original','NA'],'categories')
            data.append(row)
    table(P/'repeat.csv',sorted(data,key=lambda r:(r['qid'],r['trial'])))
    tables = build(P)
    sums = read(P/'sums.json')
    check(len(sums)==len(tables['contrasts'])==240,'contrast coverage')
    for row in tables['contrasts']:
        expected = sums['/'.join([row['qid'],row['rule'],row['pair']])]
        check(all(row[k]==Q(v) for k,v in expected.items()),'independent aggregate')
    for row in tables['summary']+tables['leave_one_out']:
        sub = [s for key,s in sums.items() if key.endswith('/'+row['rule']+'/'+row['pair'])
               and key.split('/')[0]!=row.get('excluded')]
        check(len(sub)==row.get('questions',30),'denominator')
        exact = sum(Q(v['left'])-Q(v['right']) for v in sub)/(5*len(sub))
        check(row['exact_pp']==exact and abs(row['pp']-float(exact))<=1e-10,'pp')
    for name,records in tables.items():
        with (P/(name+'.csv')).open('xb') as f:
            f.write(encode(records))
    files = [P/(name+'.csv') for name in ['metadata','pool','repeat',*tables]]
    save(P/'release.json',dict(checked=now(),rows={name:len(v) for name,v in tables.items()},
                               sha256={x.name:sha(x) for x in files}))
    seal('release',files+[P/'release.json',P/'independent.lock.json'])
    for x in files:
        with (R/x.name).open('xb') as dest:
            dest.write(x.read_bytes())
    for row in tables['summary']:
        print(*(row[k] for k in ['rule','pair','pp','min_pp','max_pp','sign_changed','decision']))


if __name__=='__main__':
    release()
