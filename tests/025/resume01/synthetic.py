"""Self-contained synthetic ZIP and stub cache. No real input reads."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path('src/025/resume01').resolve()))
from offline import *
import socket,tempfile,warnings,math,statistics,gzip
from unittest.mock import patch

passed=[]
def reject(label,fn,*args):
    try:
        fn(*args)
    except (AssertionError,PermissionError,zipfile.BadZipFile,FileNotFoundError):
        passed.append(label)
    else:
        raise AssertionError(label)

def pack(items):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            for f,b in items:
                z.writestr(f,b)
    return buf.getvalue()

def mockdata():
    spec=source.whitelist()
    stub={'docs/RESULTS.md':b'SFTtop1shuf DsftRand'}
    for i,f in enumerate(list(spec)[2:10]):
        group=i%2
        name='positive_top1_random_order' if group else 'positive_random'
        train=dict(method='sft',model_id='toy',model_revision='toy',data_path='data/math/t1/'+name+'.jsonl',
            data_sha256='fake'+str(group),shuffle_train='true',seed=42,epochs=2,value='1e-5',schedule='cosine',
            warmup_ratio=0.1,max_length=4096,global_batch=256,bsz=1,grad_accum=32,save_steps=1,dense_save_steps=20,
            sparse_save_interval=5 if group else 25)
        stub[f]=(f'- name: t1\n  name: {source.ST[i//2]}\n- name: {name}\n'+
                '\n'.join(f'{k}: {v}' for k,v in train.items())).encode()
    records=[]
    for f,d in spec.items():
        if 'group' not in d:
            continue
        s=d['student']
        j=source.ST.index(s)
        g=int(d['group']=='R')
        pairs=[(8,0),(3,5),(5,3),(0,0),(8,8),(1,1),(3,4),(5,2)]
        order=list(range(1319))
        if g:
            order.reverse()
        counts=[pairs[(i+j)%8][g] for i in order]
        answers=['1'*c+'0'*(8-c) for c in counts]
        rates=[col.count('1')/1319 for col in zip(*answers)]
        sd=statistics.stdev(rates)
        metrics=dict(accuracy_mean=sum(rates)/8,accuracy_std=sd,accuracy_stderr=sd/math.sqrt(8),
                 num_examples=1319,num_repeats=8,per_repeat_accuracy=rates)
        for k in model.K:
            metrics['pass@'+str(k)]=np.mean(model.H[counts,model.K.index(k)])
        stub[f]=gzip.compress(json.dumps(dict(student=s,task_ids=['toy'+str(i) for i in order],
                         correct=answers,metrics=metrics)).encode(),mtime=0)
        d['sha256']=sha(stub[f])
        records.append(dict(student=s,teacher='T1',benchmark='GSM8K',method=source.METHOD[d['group']],
                 metrics=metrics,protocol=source.EVAL,matrix=f[len('evidence/'):],matrix_sha256=d['sha256']))
    stub['evidence/registry.json']=json.dumps(dict(records=records+[dict(teacher='toy')]*557)).encode()
    return spec,stub

def main():
    assert not (R/'protocol.json').exists()
    begin=check_time()
    start=original()
    reject('network blocked at socket creation',socket.socket)
    reject('old reader disabled',audit.read,'toy')
    reject('old path refused',output,OLD)
    reject('public path refused',output,R)
    ev=[]
    def event(action,f,**kw):
        ev.append(action)
    with tempfile.TemporaryDirectory(dir=P) as tmp:
        root=Path(tmp)
        whitelist,stub=mockdata()
        local={f:stamp(stub[f]) for f in list(whitelist)[:11]}
        remote={f:stamp(stub[f]) for f in list(whitelist)[11:]}
        items=[(k,stub[k]) for k in remote]
        for f in local:
            (root/f).parent.mkdir(parents=True,exist_ok=True)
            (root/f).write_bytes(stub[f])
        packet=root/'toy.zip'
        buf=pack(items)
        packet.write_bytes(buf)
        box=stamp(buf)
        args=[root,packet,local,remote,box,event]
        reject('unfrozen',load_all,*args,False)
        reject('missing cache',load_all,root/'none',*args[1:],True)
        reject('package SHA',archive,buf,box|dict(sha256='bad'),remote,event)
        reject('member SHA',archive,buf,box,remote|{items[0][0]:dict(size=len(items[0][1]),sha256='bad')},event)
        link=zipfile.ZipInfo(items[0][0])
        link.external_attr=(stat.S_IFLNK|0o777)<<16
        for label,new in [('duplicate',items[:-1]+[items[0]]),('missing member',items[1:]),
                          ('traversal',[('../unexpected',b'')]+items[1:]),('link',[(link,items[0][1])]+items[1:])]:
            bad=pack(new)
            reject(label,archive,bad,stamp(bad),remote,event)
        bad=bytearray(buf)
        bad[buf.index(items[0][1])+15]^=1
        reject('CRC failure',archive,bad,stamp(bad),remote,event)
        data=load_all(*args,True)
        assert set(data)==set(whitelist)
        wire(data,event)
        reject('not on list',run.read,'extra')
        obj={'student':source.ST[0],'task_ids':['a','b'],'correct':['0'*8,'1'*8]}
        for key,change in [('wrong student',dict(student=source.ST[2])),('duplicate ID',dict(task_ids=['a','a'])),
                            ('nonbinary',dict(correct=['2'*8]*2))]:
            reject(key,audit.index,obj|change,source.ST[0],'T',2)
        with patch.object(audit,'whitelist',lambda:whitelist):
            tables,result=compute(data,event,True)
        assert result['distinct']==8
        save_tables(tables,root)
        reject('output collision',output,root)
        rebuild.main()
        passed.extend(['11 + 7 inputs','reordered exact ID matches both ways','compressed paired counts',
                       'independent 10000 draws and refits','reconstruction'])
    assert model.stage(.5,.1,[1,1,1,-1],[.1]*4,1)==5
    assert model.stage(.499,.1,[1]*4,[1]*4,1)==2
    assert model.stage(.5,0,[1]*4,[1]*4,1)==3
    assert model.stage(1,1,[1]*4,[1,0,1,1],1)==4
    assert model.stage(1,1,[1]*4,[1]*4,-1)==4
    assert model.stage(1,1,[1,1,0,0],[1]*4,1)==4
    assert original()==start
    passed.extend(['thresholds','original evidence unchanged'])
    out=dict(version=version(),tests=passed,ok=True,at=source.now(),seconds=check_time()-begin,
            cpu=time.process_time(),peak=run.peak(),blocked=net,max_draw_difference=result['max_draw_difference'])
    put(P/'test.json',out)
    print(len(passed),'checks OK',out['seconds'])
if __name__=='__main__':
    main()
