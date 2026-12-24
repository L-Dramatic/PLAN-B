"""Public verifier. Only the released 008 shards and policy receipts are needed."""
import io,sys,re
from collections import defaultdict
from functools import lru_cache
from store import *
from primary import choose,freeze
from metrics import *


@lru_cache(None)
def number(s):
    return F(s)


def records(root,ds,m,r,j,b):
    name = filename(ds,m,r,b,j)
    streams = []
    for folder in ('pilot','repeat'):
        with (root/folder/name).open(newline='',encoding='utf8') as f:
            streams.append(list(csv.DictReader(f)))
    assert len(streams[0])==len(streams[1])==5000
    seen = []
    for index,(p,y) in enumerate(zip(*streams,strict=True)):
        q = p['qid']
        t = (b-1)*500+index%500+1
        if index%500==0:
            seen.append(q)
        assert seen[-1]==q and seen==sorted(set(seen))
        assert re.fullmatch('[0-9a-f]{16}',q)
        assert all(p[k]==y[k]==str(v) for k,v in key(ds,m,q,t,r).items())
        assert p['S']==p['A']+p['B'] and p['S'] in CELLS['T']
        yield q,t,p,y


def restore(root,m):
    for j in range(1,4):
        for b in range(1,5):
            for q,t,p,y in records(root,'AIME',m,'WR',j,b):
                yield q,p['S'],number(y['I_U']),number(y['C_U'])


def process(out,root,ds,m,r,policy):
    tag = dict(dataset=ds,model=m,regime=r)
    events = {rule:defaultdict(Counter) for rule in 'UF'}
    flags,sequence,examples = {},[],{}
    spend = defaultdict(list)
    stops = Counter()
    for j in range(1,4):
        for b in range(1,5):
            for q,t,p,y in records(root,ds,m,r,j,b):
                if t==1:
                    sequence.append(q)
                if (t-1)%500==0 and b>1:
                    assert q in sequence[10*j-10:10*j]
                fl = (int(y['Qstar']),int(y['full_pool']))
                assert flags.setdefault(q,fl)==fl
                s,same = p['S'],int(y['same_slot'])
                assert same in (0,1) and (not same or (r=='WR' and s[0]=='1'))
                decisions = choose(policy,s)
                assert all(p[k]==a for k,a in decisions.items())
                assert int(y['I_n'])>=int(y['G_n'])>=2
                for lane in 'IGT':
                    cost = int(y[lane+'_cost'])
                    assert cost==int(y[lane+'_parent'])+int(y[lane+'_child'])<=250000
                    assert cost+int(y[lane+'_remain'])==250000
                    assert y[lane+'_stop'] in ('exhausted','budget')
                    if r=='NR':
                        assert y[lane+'_unique']==y[lane+'_n']
                for k in METHODS:
                    lane = 'I' if decisions.get(k,k)=='I' else 'G'
                    stops[k,'exhausted'] += int(y[lane+'_stop']=='exhausted')
                    stops[k,'exact'] += int(y[lane+'_exact_exhausted'])
                    stops[k,'C'] += int(decisions.get(k,k)=='C')
                    for col in ('cost','remain','n'):
                        val = int(y[lane+'_'+col])
                        spend[k,col].append(val)
                        if k=='T':
                            assert val==int(y['T_'+col])
                a = p['T']
                for k in 'ICLT':
                    hit,n,f = [int(y[k+'_'+x]) for x in ('in','top','F')]
                    assert 0<=f<=hit<=1 and n and (n!=1 or f==hit)
                    assert number(y[k+'_U'])==F(hit,n)
                for x in ('U','F','top','in'):
                    assert y['T_'+x]==y[a+'_'+x]
                for rule in 'UF':
                    i,c,l = [number(y[k+'_'+rule]) for k in 'ICL']
                    z = number(y['T_'+rule])
                    assert z==i+(a=='C')*(c-i)
                    events[rule][q,b][s,same,i,c,l] += 1
                    for k,x in zip('ICL',(i,c,l)):
                        kind = y['T'+k+'_kind']
                        if z!=x or kind!='same':
                            group = (rule,k,(z>x)-(z<x),kind)
                            if group not in examples or (q,t)<examples[group][:2]:
                                examples[group] = (q,t,s,a,z,x)
    assert sequence==sorted(set(sequence)) and len(sequence)==30
    for (rule,base,sign,kind),(q,t,s,a,z,x) in sorted(examples.items()):
        out['examples'].append(dict(**tag,rule=rule,base=base,sign=sign,kind=kind,qid=q,trial=t,
                                    state=s,T_action=a,T_score=z,base_score=x))
    for (k,col),vals in spend.items():
        out['budget'].append(dict(**tag,method=k,field=col,rows=len(vals),C_actions=stops[k,'C'],
                                  exhausted=stops[k,'exhausted'],exact_exhausted=stops[k,'exact'],
                                  count_two=vals.count(2) if col=='n' else 'NA',**distribution(vals)))
    for rule,data in events.items():
        assert len(data)==120 and all(h.total()==500 for h in data.values())
        summarize(out,dict(**tag,rule=rule),sequence,data,policy,flags)
    return sequence


def decision(out,m,source):
    def rows(tab):
        return [x for x in out[tab] if x['dataset']=='BRUMO' and x['model']==m]
    def primary(tab):
        return next(x for x in rows(tab) if x['regime']=='WR' and x['rule']=='U')
    act = primary('actual')
    h = primary('policies')['H']
    g = act['G']
    status = dict(space=h>=F(1,4),transfer=g>=F(1,4),
                  varying=len({x['action'] for x in source['T'].values()})==2,
                  beats_TA=act['T']>act['TA'],beats_TB=act['T']>act['TB'])
    failures = [k for k,v in status.items() if not v]
    for r in REG:
        full = [x for x in rows('actual') if x['regime']==r]
        checks = [x for x in full+rows('blocks')+rows('leave_one_out') if x['regime']==r]
        assert len(checks)==36
        status[r+'_positive'] = sum(x['strict'] for x in checks)
        for x in checks:
            if not x['strict']:
                failures.append(r+'_'+x['rule']+'_'+str(x['subset']))
        w = next(x['W_T'] for x in full if x['rule']=='U')
        status[r+'_W_positive'] = w>0
        if w<=0:
            failures.append(r+'_W')
    for x in rows('sensitivity'):
        if x['strict']!=1:
            failures.append(x['regime']+'_'+x['rule']+'_'+x['subset']+('_NA' if not x['Q'] else ''))
    status['subsets_positive'] = sum(x['strict']==1 for x in rows('sensitivity'))
    assert len(rows('sensitivity'))==12
    return dict(model=m,H=h,G=g,**status,failures='|'.join(failures) or 'none',
                screen='insufficient_space' if h<F(1,4) else 'transfer_shortfall' if g<F(1,4)
                else 'other_failure' if failures else 'discuss_only',passed=int(not failures))


def build(root):
    out = defaultdict(list)
    policy = {m:freeze(restore(root,m)) for m in MODELS}
    assert policy==read(root/'source_policy.json')['tables']
    receipt = read(root/'actions.json')
    assert sha(root/'source_policy.json')==receipt['source_sha256']
    assert len(receipt['sha256'])==96 and all(sha(root/k)==v for k,v in receipt['sha256'].items())
    ids = {}
    for ds in DS:
        for m in MODELS:
            for r in REG:
                qs = process(out,root,ds,m,r,policy[m])
                assert ids.setdefault(ds,qs)==qs
                print('Rebuilt',ds,m,r,flush=True)
    assert not set(ids['AIME']).intersection(ids['BRUMO'])
    for m in MODELS:
        out['decision'].append(decision(out,m,policy[m]))
    return out


def encode(rows):
    f = io.StringIO(newline='')
    w = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode('utf8')


if __name__=='__main__':
    assert __debug__
    root = Path(sys.argv[1]) if len(sys.argv)>1 else R
    out = build(root)
    for name,rows in out.items():
        assert encode(rows)==(root/(name+'.csv')).read_bytes(),name
    print('Exact public rebuild',len(out),out['decision'])
