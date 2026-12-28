"""Toy mixed parameter projection, byte keys only."""
import sys,json
from unittest.mock import patch
sys.path.insert(0,'src/034')
import blind
data={k:dict(head=k,w=([0]*1024 if k!='A' else []),scales=[2,3,4]) for k in 'APBTYZL'}
with patch('blind.source') as f:
    f.return_value.read_bytes.return_value=json.dumps(data,indent=2).encode()
    assert set(blind.references([2,3]))==set('ABT')
print('PASS reference projection')
