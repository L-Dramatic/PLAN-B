"""Reconstruct and join only after the action lock."""
from inputs import *
import primary as a


def compare(row,old,refs,tabs,tops):
    for k in 'ILC':
        if k in old['scores']:
            check(list(tabs[k].items())==list(old['scores'][k].items()) and tops[k]==old['tops'][k],'native vote',k)
    for name,d in refs.items():
        if name in ('005','006'):
            check(all(d[k]==str(v) for k,v in old['row'].items()),'private/public',name)
        for k in 'ILC':
            if k+'_top' not in d:
                check(k=='C' and name=='005','missing score')
                continue
            u = row[k+'_U']
            if name=='007':
                check(int(d[k+'_num'])==u.numerator and int(d[k+'_den'])==u.denominator or
                      a.F(int(d[k+'_num']),int(d[k+'_den']))==u,'007 score')
            for s in ('top','in','F','U'):
                col = k+'_'+s
                if col in d:
                    check(d[col]==str(row[col]),'public score',name,col)
        for col,x in row.items():
            if col.startswith(('I_','G_')) and col in d:
                check(str(x)==d[col],'historical fee',name,col)
            if name=='004' and col in ('C_top','C_in','C_F'):
                check(str(x)==d[col],'004 C')
        if name=='004':
            for k in ('IL','IC','LC'):
                diff = a.changes(tops[k[0]],tops[k[1]],None)
                check(all(int(d[k+'_'+c])==diff[c] for c in ('set','flip')),'004 changes')


def run(item,reg,v,w,g,pilot,policy,refs):
    nr = reg=='NR'
    obj = item[reg]
    paths = a.replay(item['order' if nr else 'stream'],v,w,nr)
    check(paths==obj['paths'],'paths')
    s = a.pilot(v,paths)
    check(s==pilot['S']==pilot['A']+pilot['B'] and
          all(pilot[k]==x for k,x in a.choose(policy,s).items()),'action')
    act = pilot['T']
    i = paths['I']['paid']
    row = dict(same_slot=int(i[0]==i[1]),Qstar=int(sum(v[k][1] for k in w)>250000),
               full_pool=int(v.keys()==w.keys()))
    tables = a.votes(v,w,paths)
    tops = {k:a.top(tab) for k,tab in tables.items()}
    tops['T'] = a.top(tables[act])
    for k,t in tops.items():
        row.update({k+'_'+name:val for name,val in a.score(t,g).items()})
    for rule in 'UF':
        x,y,z = (row[k+'_'+rule] for k in 'ICT')
        check(z==x+int(act=='C')*(y-x),'selector identity')
    pay = a.costs(v,paths)
    pay['T'] = pay['G' if act=='C' else 'I']
    for lane,fee in pay.items():
        row.update({lane+'_'+k:x for k,x in fee.items()})
    compare(row,obj,refs,tables,tops)
    for k in 'ICL':
        row.update({'T'+k+'_'+s:x for s,x in a.changes(tops['T'],tops[k],g).items()})
    return row,dict(tables=tables,tops=tops)


if __name__=='__main__':
    guard('tests','source','confirmed','pilots')
    tables = read(OUT/'source_policy.json')['tables']
    folder = OUT/'repeat'
    folder.mkdir()
    files = []
    for ds in DS:
        keys,origins = inputs(ds)
        for m in MODELS:
            for j,qs in slices(keys):
                ref = lookup(ds,m,j,qs)
                actions = {r:shards('pilot',ds,m,r,j,qs) for r in REG}
                buf = {(r,b):[] for r in REG for b in range(1,5)}
                for q in qs:
                    v,w,g = origins[m,q]
                    p = P/f'{ds}-{m}-{q}.gz'
                    files.append(p)
                    with gzip.open(p,'xt',encoding='utf8',compresslevel=1) as file:
                        for t,item in trials(ds,m,q):
                            proof = {}
                            for r in REG:
                                tag = key(ds,m,q,t,r)
                                row,proof[r] = run(item,r,v,w,g,actions[r][q,t],tables[m],ref[r,q,t])
                                buf[r,tag['block']].append(dict(**tag,**row))
                            file.write(json.dumps(proof,separators=(',',':'))+'\n')
                for (r,b),rows in buf.items():
                    f = folder/filename(ds,m,r,b,j)
                    check(len(rows)==5000,'partition')
                    write_csv(f,rows)
                    files.append(f)
                print(ds,m,j,now())
    seal('main',files+[P/'pilots.lock.json'])
