"""Serial stage wrapper. Only exception type and line numbers leave the process."""
from common import *
import runpy,time,traceback,re

if __name__=='__main__':
    name = sys.argv[1]
    assert name in ('metadata','freeze','fetch','bind','pairs','score','verify','publish','rebuild')
    k = len(list(P.glob(name+'-*.time.json')))+1
    tag = name+'-'+str(k)
    start = time.perf_counter()
    status = 'ok'
    begin = now()
    try:
        budget()
        runpy.run_path('src/019/'+name+'.py',run_name='__main__')
    except Exception as e:
        status = type(e).__name__
        frames = [(Path(t.filename).name,t.lineno,t.name) for t in traceback.extract_tb(e.__traceback__)]
        save(P/(tag+'.err'),dict(status=status,frames=frames))
        print(status,frames[-4:])
    finally:
        rec = dict(begin=begin,status=status,seconds=time.perf_counter()-start,cpu=time.process_time(),peak_bytes=peak(),disk=disk())
        save(P/(tag+'.time.json'),rec)
        print(rec)
    if status!='ok':
        sys.exit(1)
