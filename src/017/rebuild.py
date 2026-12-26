"""Read-only reconstruction. Run at repository root with assertions enabled."""
from pathlib import Path
from export17 import verify

if __name__=='__main__':
    assert __debug__
    verify(Path('reports/017'))
