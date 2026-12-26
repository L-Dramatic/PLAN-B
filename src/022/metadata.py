from access import *

if __name__=='__main__':
    prior,f=pins()
    for k,v in f.items():
        acquire(k,P/'upstream'/k,'https://raw.githubusercontent.com/vashistht/rollout_reuse/'+GIT+'/'+k,12*2**20,v)
        print(k,'ok',flush=True)
    p=P/'upstream/README.md'
    proof=P/'card.json'
    acquire('README.md',p,ROOT+'README.md',2**20,read(proof)['sha256'] if proof.exists() else None)
    if not proof.exists():
        save(proof,dict(sha256=sha(p),size=p.stat().st_size))
    print('metadata',total())
