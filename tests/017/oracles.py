"""Invented inputs only. Enumerate every pair of subsets on small pools."""
from itertools import combinations,product
from collections import Counter
from fractions import Fraction as F
from math import comb
import domain,integral,alternate,transfer


def brute(left,right,gold,clean,params):
    marked = Counter()
    count = hit = 0
    values = [0]*len(params)
    for a,b in product(combinations(left,4),combinations(right,4)):
        if clean and any(v in ('No','ERR','') or d==0 for v,d in a+b):
            continue
        freq = {}
        for label,d in a+b:
            freq[label] = (sum(x==label for x,_ in a),sum(x==label for x,_ in b))
        z = tuple(sorted(freq.values()))
        marked[z,freq.get(gold,(0,0))] += 1
        count += 1
        if gold not in freq:
            continue
        hit += 1
        for k,(w,r) in enumerate(params):
            weight = w.numerator*r.denominator
            complement = (w.denominator-w.numerator)*r.denominator
            extra = r.numerator*w.denominator
            scores = {name:x*weight+y*complement+(extra if x and y else 0) for name,(x,y) in freq.items()}
            mx = max(scores.values())
            if scores[gold]==mx:
                values[k] += 840//list(scores.values()).count(mx)
    return marked,hit,values,count


def trial(pair,gold,clean):
    zs,grid,params,winners = domain.universe()
    f = integral.frequency(pair,clean)
    blind = integral.polynomial(f)
    n = integral.check_capacity(blind,*integral.size(f))
    joint,hit = integral.marked(f,gold,blind)
    ans = integral.score(joint,zs,winners)
    assert (joint,hit,ans,n)==brute(*pair,gold,clean,params)
    decoded = [tuple(zip(*v)) for v in pair]
    assert alternate.solve(decoded,gold,clean,params)==(blind,joint,hit,ans)
    return ans,n


def pipeline():
    import explain,export17
    zs,grid,params,win = domain.universe()
    data,features,proofs = {},{},{}
    for c in 'HA':
        data[c],features[c] = {},{}
        for j in range(30):
            q = c+str(j)
            a,b = (120,16) if c=='H' else (16,120)
            pair = [[('g',1)]*a+[('a',1)]*(127-a)+[('ERR',1)],
                    [('g',1)]*b+[('b',1)]*(128-b)]
            features[c][q] = pair
            for clean in (False,True):
                f = integral.frequency(pair,clean)
                marked,hit = integral.marked(f,'g',integral.polynomial(f))
                proofs[q,clean] = marked,hit,integral.score(marked,zs,win)
            data[c][q] = tuple(proofs[q,g][2] for g in (False,True))
    sel = transfer.choices(data)
    raw = export17.scored(data,proofs,features,None)
    out = export17.create(data,sel,data,raw)
    assert len(out['leave_one_out'])==60 and len(out['selection'])==62
    assert len(explain.examples(data,proofs,out['transfer']))==436


def tests():
    zs,grid,params,win = domain.universe()
    z = tuple(sorted([(2,0),(0,2),(1,1),(1,0),(0,1)]))
    j = zs.index(z)
    assert all(win[i][j]!=((1,1),) for i,(w,b) in enumerate(params) if not b)
    example = next(domain.direct([(F(1,2),F(1))],zs))
    assert example[j]==((1,1),) and example in win
    assert len(win[grid[F(1,2),0]][j])==3
    assert win[grid[0,0]][j]==((0,2),) and win[grid[1,0]][j]==((2,0),)
    assert all(win[i][zs.index(((4,4),))]==((4,4),) for i in range(274))
    assert len(win[grid[F(1,2),0]][zs.index(((0,1),)*4+((1,0),)*4)])==8
    assert all((1-w,b) in grid for w,b in params)
    assert integral.D==113806224000000
    cases = [('aaaa','aaaa','a'),('abcd','efgh','h'),('abcd','abcd','b'),
             ('abcd','abcde','missing'),('aabbc','bbaac','c'),('aabccf','abdgge','g'),
             ('abcdefg','jjkkaaa','a'),(['No','ERR','','a','a','b'],['a','b','a','c','ERR'],'No'),
             (['No','ERR','','No'],['ERR','No','','ERR'],'ERR')]
    checked = 0
    answers = []
    for j,(x,y,g) in enumerate(cases):
        pair = [[(s,int(j!=7 or i!=3)) for i,s in enumerate(side)] for side in [x,y]]
        for clean in (False,True):
            vals,n = trial(pair,g,clean)
            if not clean:
                assert n==comb(len(x),4)*comb(len(y),4)
                checked += n
            if j==8 and clean:
                assert n==0
            rotated = pair[::-1]
            swap,_ = trial(rotated,g,clean)
            for i,(w,b) in enumerate(params):
                assert vals[i]==swap[grid[1-w,b]]
            if j==4:
                renamed = [[('id'+s,l) for s,l in side[::-1]] for side in pair]
                assert (vals,n)==trial(renamed,'id'+g,clean)
            if j==6 and not clean:
                answers.append(vals)
                answers.append(trial(pair,'j',False)[0])
    # Only the other group changes labels. The fixed source sees no target scores.
    v,u = answers
    assert u!=v
    source = {'a':(v,v),'b':(u,u)}
    one = transfer.choices({'H':source,'A':{'x':(u,u),'y':(u,u)}})
    two = transfer.choices({'H':source,'A':{'x':(v,v),'y':(v,v)}})
    assert one['H']==two['H']
    assert integral.select([1]*len(params),params)==(grid[F(1,2),0],)*2
    assert integral.select(v,params)==alternate.pick([v],params)
    pipeline()
    return dict(patterns=len(zs),positions=sum(len(set(z)) for z in zs),w_count=len({w for w,b in grid}),
                raw_points=len(grid),signatures=len(params),linear=sum(b==0 for w,b in params),
                examples=len(cases),original_subset_pairs=checked,swap=True,rename=True,source_invariant=True)
