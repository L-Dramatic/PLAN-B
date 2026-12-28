"""Frozen row design. The check uses a complement of a logical set."""
import hashlib
from itertools import product

def bit(b,g,strategy):
    return hashlib.sha256(f"plan-b-034-v1|{b}|{g}|{strategy}".encode("ascii")).digest()[0]&1

def choose(b,g,strategy,half):
    assert strategy in ('D','U') and half in (0,1)
    flag=bit(b,g,strategy)^half
    if strategy=='D':
        return (0,1) if flag==0 else (2,3)
    return (0,3) if flag==0 else (1,2)

def verify_rows(b,g,k,h):
    key='|'.join(['plan-b-034-v1',str(b),str(g),k])
    side=int(hashlib.sha256(key.encode()).hexdigest()[:2],16)%2
    slots=set()
    for row in range(4):
        question,direction=divmod(row,2)
        if question==(side ^ (direction if k=='U' else 0)):
            slots.add(row)
    return slots if not h else set(range(4))-slots

def plan(b,n=512):
    results={}
    for h,k in product(range(2),'DU'):
        index=[]
        for g in range(n):
            rows=choose(b,g,k,h)
            assert set(rows)==verify_rows(b,g,k,h)
            assert {j%2 for j in rows}=={0,1}
            assert (rows[0]//2==rows[1]//2)==(k=='D')
            index.extend(4*g+j for j in rows)
        assert index==sorted(set(index)) and len(index)==2*n
        results[k+str(h)]=index
    for k in 'DU':
        a,c=(set(results[k+h]) for h in '01')
        assert not a&c and a|c==set(range(4*n))
    for h in '01':
        shared=set(results['D'+h])&set(results['U'+h])
        assert len(shared)==n and {x//4 for x in shared}==set(range(n))
    return results

def jobs():
    return product(range(16),range(2),'DU','BT')

def name(b,h,k,head):
    return f'{b:02d}-{h}-{k}-{head}'
