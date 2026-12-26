from common import *
from history import history
import platform,subprocess,pyarrow,numpy
sys.path.insert(0,'tests/021')
import synthetic

if __name__=='__main__':
    budget()
    assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==BASE
    assert sha(R/'TASK.md')=='63805516b516964e595dac457826a942b9c0f663a963def05177d69a88b7127f'
    files=[R/'TASK.md',*sorted(Path('src/021').glob('*.py')),*sorted(Path('tests/021').glob('*.py'))]
    for f in files[1:]:
        compile(f.read_bytes(),str(f),'exec')
    tests=synthetic.tests()
    print(tests,flush=True)
    old=history()
    cfg=dict(round='PLAN-B 021 v1.0',start=START.isoformat(),base=BASE,at=now(),synthetic=tests,
      history=old,frozen={f.as_posix():sha(f) for f in files},
      prior='019 N3=794 below training threshold 1024, J +47.063387567 pp. 020 stop upheld. Prior evidence and exploratory reweighting in TASK 1; not a new holdout.',
      input=dict(repo=REPO,revision=REV,windows='1-64 and 937-1000 only, split after 32 and 968',columns='TASK 3 and 4. No text or gts, binding opcode key projection only.'),
      selection='Reconstruct original e,b,a for 794 only. Complete unique passed 2..4096 EOS only last. P+T<=2048. New distinct e,u,v with j<k, 10max<=11min. Min span then i,j,k. K=min(48,min cell); if K<32 stop. Ascending SHA256 UTF8 PLAN-B-021-v1|qid then qid.',
      isolation='Freeze then lock triples and list, then selected teacher logp only. Shuffle execution positions by deterministic index digest only. Student sees anonymous arrays. Lock full student outputs before reverse 8-path audit and any joint metrics.',
      teacher='019 float64 micro round each ties even, rational mean. Also noEOS and unrounded flips. W u,v and X e,u and e,v equal.',
      student=dict(repo=MODEL,revision=MREV,weight=WEIGHT,device='idle single local CUDA or CPU',seed=SEED,
         mode='Transformers built-in Qwen3, offline local safetensors, FP32 eager deterministic, eval, inference_mode, no cache TF32 AMP. P-1..P+T-2 head chunks 64, attention ones. fsum then micro round; also without EOS.',
         validation='Synthetic labels incl EOS and CE, then warm 256, time 512/1024/2048. 1.5 max seconds per token times formal+16384 vs remaining-1200. Reverse e,u per first hash per cell, CE chunks 31. Max abs 5e-4 mean abs 1e-4.'),
      primary='All selected questions equal, X edges half. Strict |d|>5000. A=(1+a*z)/2. W_R-X_R; strongest W SGU and X SGUEL per scope. TASK 6 all diagnostics. 10000 PCG64 seed 21021 stratified by cell hash rank. Sorted sum4 positions 250,9750.',
      sensitivity='0, noEOS 5000, 10000 individually. Separate <=5% subset, nearest rank quartiles. Slot audit excluded from baselines.',
      gate='TASK 7 first hit: blocked; K<32 or clear<60; W_R<60 or G_W<5; D<10 or lower<=0 or deleted D<=0; G_X>3 or B_X>=80; any sensitivity D<=0 or deleted G_W<=0; research review only. No training or 022.',
      limits=dict(cores=4,ram_GiB=12,vram_GiB=6,disk_GiB=8,seconds=14400,reserve=1200,fee=0,HF_MiB=1536,wheels_MiB=768,formal=1179648,extra=65536,max_answers=576),
      environment=dict(os=platform.system(),python=platform.python_version(),numpy=numpy.__version__,pyarrow=pyarrow.__version__,inference='separate CUDA-capable torch 2.7.0 Python 3.13.3, isolate missing wheels only after support'),
      commands=['python -B src/021/meter.py '+v for v in STAGES])
    save(R/'protocol.json',cfg)
    paths=[]
    for f in files+[R/'protocol.json']:
        v='snapshot/'+f.name
        put(P/v,f.read_bytes())
        paths.append(v)
    lock('freeze',paths)
