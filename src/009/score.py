"""Post-lock only. First use of gold for correctness and reward."""
from store import *
from fractions import Fraction as F
from collections import Counter

BASELINES = ['8','14','32','ASC','ESC']


def classify(change,y8,y32):
    if not change:
        check(y8==y32,'constant')
        return 'same_right' if y8 else 'same_wrong'
    check(not (y8 and y32),'different')
    return 'fix' if y32 else 'harm' if y8 else 'wrong_switch'


def category(x):
    return 'empty' if x=='' else 'No' if x=='No' else 'missing_like' if x in ('None','null','NaN','N/A','NA') else 'other'


def scored(r,g):
    row = {**key(r),**{k:r[k] for k in ('S8','S32','D8','D32','dS','dD')}}
    for k,(winner,n,cost) in r['predictions'].items():
        row['n'+k] = n
        row['y'+k] = int(winner==g)
        row['t'+k] = cost
    row['dg'] = row['y32']-row['y8']
    row['kind'] = classify(r['dS'],row['y8'],row['y32'])
    check(r['dS']-row['dg']==dict(fix=0,harm=2,wrong_switch=1,same_wrong=0,same_right=0)[row['kind']],'mechanical')
    for k,left,right in [('S',r['S8'],r['S32']),('D',r['D8'],r['D32']),('g',row['y8'],row['y32'])]:
        row[k+'reward8'],row[k+'reward32'] = 2*left-1,2*right-1
        net = F(2*right-1)-F(32*3,400)-(2*left-1-F(8*3,400))
        check(net==2*row['d'+k]-F(18,100),'net reward')
        row[k+'net'] = str(net)
    return row


if __name__=='__main__':
    guard('tests','input','states','training','actions')
    data = read(P/'features.json')
    labels = read(P/'gold.json')
    gold,counts = {},Counter()
    for item in data:
        q = item['qid']
        val = str(labels[q])
        gold[q] = val if val in item['answers'] else object()
        counts['absent'] += int(val not in item['answers'])
        counts['duplicate_slots'] += 128-len(set(item['answers']))
        for x,c in zip(item['answers'],item['fees']):
            counts[category(x)+'_slots'] += 1
            counts[category(x)+'_tokens'] += c
    rows = read(P/'states.json')
    result = []
    features = {x['qid']:x for x in data}
    offsets = {x['qid']:i for i,x in enumerate(data)}
    order = (P/'permutations.bin').read_bytes()
    for r in rows:
        result.append(scored(r,gold[r['qid']]))
        item = features[r['qid']]
        pos = (r['seed']*200+offsets[r['qid']])*128+(32 if r['side']=='B' else 0)
        slots = order[pos:pos+32]
        seq = [item['answers'][i] for i in slots]
        seen = set()
        for i,x in zip(slots,seq):
            if x in seen:
                counts['repeat_occurrences_32'] += 1
                counts['repeat_tokens_32'] += item['fees'][i]
            seen.add(x)
        for k,(x,n,cost) in r['predictions'].items():
            if seq[:n].count(x)>1:
                counts[k+'_repeated_winner'] += 1
                counts[k+'_repeated_winner_path_tokens'] += cost
            counts[k+'_'+category(x)+'_wins'] += 1
            counts[k+'_'+category(x)+'_winner_path_tokens'] += cost
    save(P/'outcome.json',result)
    save(P/'inventory.json',counts)
    seal('result',[P/'outcome.json',P/'inventory.json',P/'actions.lock.json'])
    print('Scored',len(result),now())
