"""锁定两套结果后才打开汇总。生成匿名公开表和独立复算用的来源信息。"""
import csv
import json
import re
from zipfile import ZipFile
from storage import ROOT, ZIP, R, D, P, frozen, validate, require, read, save, sha, digest, now


def reference(cfg):
    name = ROOT+'wmv_result.json'
    with ZipFile(ZIP) as z:
        data = z.read(name)
    require(digest(data)==cfg['reference_sha256'],'reference hash')
    obj = json.loads(data)
    methods = obj.get('token_budget',{}).get('conditions',{}).get(
        'rm25pct_full_x1',{}).get('methods',{})
    out = {'meta':{k:obj.get('meta',{}).get(k) for k in cfg['meta']}}
    for m,tag in [('L','prefix_linear'),('C','prefix_cubic')]:
        hits = [e for e in methods.get(tag,{}).get('entries',[]) if e.get('token_point')==250000]
        out[m] = {k:hits[0].get(k) if len(hits)==1 else None for k in cfg['precision']}
        out[m+'_matches'] = len(hits)
    save(P/'reference.json',dict(opened=now(),sha256=digest(data),entries=out))
    return out


def release():
    cfg = frozen()
    first = validate('main')
    second = validate('independent')
    result = read(P/'independent.json')
    require(not any(result['differences'].values()),'independent check failed')
    ref = reference(cfg)
    audit = read(P/'audit.json')
    tested = read(P/'tests.json')
    counts = result['checked']
    local = dict(cross=audit['cross'],tests=tested['ok'],independent=not any(result['differences'].values()),
                 order_and_winners=all(counts[k]==15000 for k in ('paid order','overflow','insertion',
                     'L winner','C winner','L scores','C scores','L correct','C correct','case')),
                 unique_gold_keys=audit['keys']==30 and counts['gold']==30 and audit['duplicates']==0,
                 lengths_verified=all(counts[k+j]==30 for k in ['init','ALL','FIRST','VALID']
                                      for j in ['_sum','_n']))
    prior = read(D/'inputs.json')
    save(R/'inputs.json',dict(local=local,audit=audit,reference=ref,
         reference_opened=read(P/'reference.json')['opened'],reference_sha256=cfg['reference_sha256'],
         prior_manifest=prior['locks']['manifest_sha256'],prior_checks=cfg['prior'],
         source_sha256=prior['source_sha256'],paper=prior['paper'],code=prior['code'],
         zip={k:v for k,v in prior['zenodo'].items() if k!='inventory'},
         protocol_sha256=sha(R/'protocol.json'),frozen=cfg['frozen'],runtime=cfg['runtime'],
         commands=cfg['commands'],exposure=cfg['exposure'],limits=cfg['limits'],
         inventory=cfg['inventory'],locks={s:dict(at=l['time'],sha256=sha(P/(s+'.lock.json')))
           for s,l in [('main',first),('independent',second)]},resources=read(P/'resources.json')))
    with (D/'diagnostics.csv').open() as f:
        mv = {r['qid']:int(r['mv_ok']) for r in csv.DictReader(f)}
    for name in ['diagnostics.csv','repeat.csv']:
        with (P/name).open() as f:
            rows = list(csv.DictReader(f))
        for d in rows:
            require(re.fullmatch('[0-9a-f]{16}',d['qid']),'invalid anonymous key')
            for k,v in d.items():
                if k=='case':
                    require(v in ['both_ok','G','H','wrong_same','wrong_diff','none'],'case')
                elif k!='qid':
                    require(v=='NA' or re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?(?:e[+-]?\d+)?',v),
                            'unexpected nonnumeric value')
            if name=='diagnostics.csv':
                for m in 'LC':
                    d[m+'_minus_MV'] = int(d[m+'_ok'])-mv[d['qid']] if audit['cross'] else 'NA'
        with (R/name).open('x',encoding='utf8',newline='') as f:
            w = csv.DictWriter(f,list(rows[0]),lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
    print(ref)


if __name__=='__main__':
    release()
