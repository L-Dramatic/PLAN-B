from ledger import *
import count


if __name__=='__main__':
    guard('isolate')
    policy = load('policy.bin')
    blind = load('blind.bin')
    gold = read(P/'labels.json')
    data = {}
    for c,group in load('features.bin').items():
        for q,pair in group.items():
            for (a,safe),b in blind[q].items():
                marked = count.joint(pair,gold[q],a,safe,b)
                data[c,q,a,safe] = marked,count.scores(marked,policy)
        budget()
    dump(P/'scores.bin',data)
    seal('scores',[P/'scores.bin'],'isolate')
