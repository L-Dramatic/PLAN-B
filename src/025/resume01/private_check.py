"""Separate offline process. Reads only the private derived tables for scientific reconstruction."""
from offline import *

if __name__=='__main__':
    begin=check_time()
    assert version()==get(R/'protocol.json')['version']
    assert sha((R/'protocol.json').read_bytes())==get(P/'lock.json')['sha256']
    assert FULL.resolve()==ROOT/FULL
    rebuild.R=FULL
    rebuild.main()
    assert not net
    put(P/'reconstructed.json',dict(at=source.now(),seconds=check_time()-begin,cpu=time.process_time(),
                                   peak=run.peak(),verified=True,network_or_process_events=net))
