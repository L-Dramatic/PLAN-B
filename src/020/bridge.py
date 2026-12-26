"""Post-action key projection. Parse only first dict of 019's trusted, pinned
binding stream, without executing pickle opcodes or decoding the gts dictionary."""
from common import *
import pickletools,re


def extract(stream):
    first = False
    name = None
    for op,arg,pos in pickletools.genops(stream):
        if op.name=='EMPTY_DICT':
            if first:
                assert name is None
                return
            first = True
        elif op.name in ('SHORT_BINUNICODE','BINUNICODE'):
            assert first and name is None and re.fullmatch('[a-f0-9]{24}',arg)
            name = arg
        elif op.name in ('BINBYTES','SHORT_BINBYTES','BINBYTES8'):
            assert name
            yield arg,name
            name = None
    raise ValueError('binding format')


if __name__=='__main__':
    cfg = guard('actions')
    assert sha(OLD/'binding.bin')==cfg['history']['binding']
    keys = load('keys.bin')
    shared = set(load('groups.bin')[2])
    with (OLD/'binding.bin').open('rb') as stream:
        mapping = {keys[z]:name for z,name in extract(stream)}
    assert len(mapping)==len(keys)==len(set(mapping.values()))
    dump('qid.bin',{q:mapping[q] for q in shared})
    lock('bridge',['qid.bin'],'actions')
