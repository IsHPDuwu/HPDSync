from pathlib import Path
from tempfile import TemporaryDirectory

import pytest


@pytest.fixture
def workspace():
    root = Path(__file__).resolve().parents[1] / 'test_workspace'
    src = root / 'src'
    src.mkdir(parents=True, exist_ok=True)
    try:
        with TemporaryDirectory(dir=src) as run:
            yield Path(run)
    finally:
        for path in (src, root):
            try:
                path.rmdir()
            except OSError:
                pass
