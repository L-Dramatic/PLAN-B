"""One allocator or one masked reranker per interpreter. JSON pipes only."""
import sys,json
from fractions import Fraction as F

def deny(event,args):
    if event in ('open','os.listdir','os.scandir','subprocess.Popen','socket.connect'):
        raise PermissionError('no file or process access')

def transfer(rule,batch):
    result=[]
    for bid,items in batch.items():
        recv,give=[],[]
        for q,line in items.items():
            h,control,t,_,_=line[:5]
            assert len(line)==5+int(rule in ['P24','Gap','Flip'])
            if rule in ('P24','T1ref','T2ref'):
                ref=line[5] if rule=='P24' else int(rule=='T2ref')
                assert ref in (0,1)
                g3,g4=[F.from_float(t[ref])-F.from_float(t[u]) for u in [2,3]]
            elif rule=='Hash':
                g3=g4=control
            elif rule=='Flip':
                g3=g4=1-line[5]
            else:
                assert rule=='Gap'
                g3=g4=F(line[5])
            assert g4>=g3>=0
            recv.append((g4,h,q))
            give.append((g3,h,q))
        seen=set()
        for i,((v,_,a),(w,_,b)) in enumerate(zip(sorted(recv),sorted(give,reverse=True))):
            if i==len(items)//2:
                break
            if v>=w:
                result.append([bid,a,b,0,None])
                break
            assert a!=b and a not in seen and b not in seen
            seen.update((a,b))
            result.append([bid,a,b,1,int(items[a][4]<=items[b][3])])
    return result

def prefix(seq,rank):
    if not 1<=rank<=len(seq):
        raise PermissionError('unpaid rank')
    return seq[rank-1]

def rerank(seq):
    if not seq:
        return 1
    # Prefix entries contain score and physical precedence for exact ties.
    return min(range(1,len(seq)+1),key=lambda i:(-prefix(seq,i)[0],prefix(seq,i)[1]))

if __name__=='__main__':
    mode=sys.argv[1]
    x=json.load(sys.stdin)
    sys.addaudithook(deny)
    if len(sys.argv)>2:
        for path in ['synthetic/full_scores','synthetic/old_answers']:
            try:
                open(path,'rb')
            except PermissionError:
                continue
            raise AssertionError('file probe passed')
        if mode=='rank':
            for seq in x.values():
                try:
                    prefix(seq,len(seq)+1)
                except PermissionError:
                    continue
                raise AssertionError('mask bypassed')
    out={q:rerank(seq) for q,seq in x.items()} if mode=='rank' else transfer(mode,x)
    json.dump(out,sys.stdout)
