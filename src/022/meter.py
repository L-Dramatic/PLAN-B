from common import *
import runpy

stage=sys.argv[1]
assert stage in STAGES
budget()
t=time.perf_counter()
rec=dict(stage=stage,begin=now(),status='ok')
try:
    runpy.run_path('src/022/'+('fetch' if stage.startswith('fetch') else stage)+'.py',run_name='__main__')
except BaseException as error:
    rec['status']=type(error).__name__
    raise
finally:
    log(P/'meter.jsonl',dict(**rec,seconds=time.perf_counter()-t,cpu=time.process_time(),peak=peak(),disk=disk()))
