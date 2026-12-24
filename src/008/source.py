"""Source gate. Neither loop opens a BRUMO trajectory."""
from inputs import *
import primary as a
import alternate as b


def train(m,qs,origins,second):
    for q in qs:
        v,w,g = origins[m,q]
        for t,item in trials('AIME',m,q):
            wr = item['WR']
            paths = wr['paths']
            if not second:
                check(paths==a.replay(item['stream'],v,w,False),'source paths',m,q,t)
                s = a.pilot(v,paths)
                tables = a.votes(v,w,paths)
                i,c = [a.score(a.top(tables[k]),g)['U'] for k in 'IC']
                check(str(i)==wr['row']['I_U'],'source score')
                yield q,s,i,c
            else:
                s,_,_,values,_ = b.evaluate(v,w,g,item['stream'],paths,False)
                yield q,s,values['C'][2]-values['I'][2]


if __name__=='__main__':
    cfg = guard('tests')
    qs,data = inputs('AIME')
    OUT.mkdir()
    policy = {m:a.freeze(train(m,qs,data,False)) for m in MODELS}
    dest = OUT/'source_policy.json'
    save(dest,dict(time=now(),use='AIME WR U only',protocol=sha(R/'protocol.json'),
                   frozen=cfg['frozen'],inputs={k:cfg['history'][k] for k in ('002','004','005')},tables=policy))
    seal('source',[dest])
    other = {m:b.learn(list(train(m,qs,data,True))) for m in MODELS}
    save(P/'alternate.json',other)
    check(other==read(dest)['tables'],'independent policy')
    seal('confirmed',[P/'alternate.json',P/'source.lock.json'])
    print('Source double check',now())
