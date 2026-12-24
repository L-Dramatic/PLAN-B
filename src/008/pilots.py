"""Read first two parent classes and costs only, without joining correctness."""
from inputs import *
from primary import choose, pilot


if __name__=='__main__':
    guard('tests','source','confirmed')
    source = OUT/'source_policy.json'
    tables = read(source)['tables']
    check(tables==read(P/'alternate.json'),'source gate')
    directory = OUT/'pilot'
    directory.mkdir()
    files = []
    for ds in DS:
        mapping,data = raw(ds)
        for m in MODELS:
            for j,qs in slices(sorted(mapping)):
                buf = {(reg,b):[] for reg in REG for b in range(1,5)}
                for q in qs:
                    parents = {int(k):x for k,x in data[m][mapping[q]][1].items()}
                    for t,item in trials(ds,m,q):
                        for reg in REG:
                            s = pilot(parents,item[reg]['paths'])
                            row = key(ds,m,q,t,reg)
                            row.update(A=s[0],B=s[1],S=s,**choose(tables[m],s))
                            buf[reg,row['block']].append(row)
                for (reg,b),rows in buf.items():
                    path = directory/filename(ds,m,reg,b,j)
                    check(len(rows)==5000,'actions')
                    write_csv(path,rows)
                    files.append(path)
        print('Pilot',ds,now())
    file = OUT/'actions.json'
    save(file,dict(source_sha256=sha(source),time=now(),rows=480000,
                   sha256={p.relative_to(OUT).as_posix():sha(p) for p in files}))
    seal('pilots',files+[file,P/'confirmed.lock.json'])
