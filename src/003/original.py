"""独立从 ZIP 重建原槽及长度差；只读首条。"""
from collections import Counter
import json
from store import B, raw_members, read, check


def rebuild():
    plain,x3 = raw_members()
    ids = {key:qid for qid,key in read(B/'mapping.json')}
    irows = [json.loads(x) for x in plain.splitlines()]
    rrows = [json.loads(x) for x in x3.splitlines()]
    init = {r['problem_num']:r for r in irows}
    regen = {r['problem_num']:r for r in rrows}
    check(len(init)==len(irows)==len(rrows)==len(regen)==len(ids)==30 and
          ids.keys()==init.keys()==regen.keys(),'independent identities')
    pools,metadata = {},{}
    for k,orig in init.items():
        q = ids[k]
        row = regen[k]
        check(row['gold_answer']==orig['gold_answer'] and type(row['gold_answer']) is str,
              'independent gold',q)
        groups,one,two = {},Counter(),Counter()
        excluded = {}
        for i,(a,p,g) in enumerate(zip(orig['all_answers'],row['all_answers'],
                                      row['regen_answers'],strict=True)):
            check(a[:2]==p[:2] and bool(g),'independent alignment',q,i)
            b = g[0]
            total,kept,cut = b[4:7]
            check(all(type(v)==int and v>=0 for v in (total,kept,cut)) and total-kept==cut,
                  'independent conservation',q,i)
            one[total-p[1]] += 1
            if len(p)>=4 and all(isinstance(v,(int,float)) for v in p[2:4]):
                two[total-sum(p[2:4])] += 1
            ok = [bool(x and len(x)>=2 and x[0] not in (None,'PARSE_FAILED')
                       and isinstance(x[1],(int,float)) and int(x[1])>0) for x in [p,b]]
            if all(ok):
                groups[i] = (str(p[0]),str(b[0]),int(p[1]),int(b[1]))
            else:
                excluded[i] = ok
        pools[q] = (orig['gold_answer'],groups,excluded)
        metadata[q] = (one,two)
    return pools,metadata
