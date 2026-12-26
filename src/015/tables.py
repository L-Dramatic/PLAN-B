"""Compare independently sealed exact results, then build publishable summaries."""
from store import *
from rebuild import build,encode


if __name__=='__main__':
    guard('dual')
    out,a,b,knots = build(P)
    for label,result in [('primal',a),('dual',b)]:
        assert read(P/(label+'.json'))==json.loads(json.dumps(result,default=str))
    files = []
    for name,items in out.items():
        path = P/(name+'.csv')
        write(path,items)
        assert path.read_bytes()==encode(items)
        files.append(path)
    save(P/'comparison.json',dict(knots=knots,subsets=len(a),tables={k:len(t) for k,t in out.items()}))
    seal('rebuild',files+[P/'comparison.json'])
    print('All sealed solutions matched',knots,now())
