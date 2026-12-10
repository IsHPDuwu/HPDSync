from datetime import date
import os
from pathlib import Path

import pytest

from core.config import Settings, Task
from core.database import Database
from core.engine import DeletionCircuitBreaker, SyncEngine
from core.storage.local import LocalStorage


@pytest.fixture
def setup(workspace):
    source = workspace / 'input'
    source.mkdir()
    db = Database(workspace / 'state.sqlite')
    try:
        yield Task(id='test', source=source), db, LocalStorage(workspace / 'backup')
    finally:
        db.close()


async def test_incremental_and_target_change(setup):
    task, db, target = setup
    (task.source / 'data').write_bytes(b'one')
    (task.source / 'node_modules').mkdir()
    (task.source / 'node_modules' / 'skip').write_bytes(b'ignore')
    engine = SyncEngine(db)
    assert (await engine.run(task, target))['uploaded'] == 1
    assert (await engine.run(task, target))['uploaded'] == 0
    assert not (target.root / 'node_modules').exists()
    assert (await engine.run(task, LocalStorage(target.root.with_name('other'))))['uploaded'] == 1


@pytest.mark.parametrize(('policy', 'enabled', 'kept'), [
    ('keep', False, True), ('mirror', False, True), ('mirror', True, False), ('trash', False, False),
])
async def test_delete_policies(setup, policy, enabled, kept):
    task, db, target = setup
    task.delete_policy = policy
    (task.source / 'removed').write_bytes(b'one')
    (task.source / 'retain').mkdir()
    (task.source / 'retain' / 'data').write_bytes(b'two')
    engine = SyncEngine(db, Settings(allow_mirror_delete=enabled))
    await engine.run(task, target)
    task.exclusions = ['retain/']
    (task.source / 'removed').unlink()
    await engine.run(task, target)
    assert (target.root / 'removed').exists() is kept
    assert (target.root / 'retain' / 'data').exists()
    if policy == 'trash':
        assert (target.root / '_trash' / date.today().isoformat() / 'removed').read_bytes() == b'one'


async def test_circuit_breaker(setup):
    task, db, target = setup
    task.delete_policy = 'trash'
    for i in range(10):
        (task.source / str(i)).touch()
    engine = SyncEngine(db)
    await engine.run(task, target)
    for i in range(6):
        (task.source / str(i)).unlink()
    with pytest.raises(DeletionCircuitBreaker):
        await engine.run(task, target)
    assert len(list(target.root.iterdir())) == 10


async def test_hash_refresh_and_verify_remote(setup):
    task, db, target = setup
    task.strict_hash = True
    source = task.source / 'data'
    source.write_bytes(b'one')
    engine = SyncEngine(db)
    await engine.run(task, target)
    mtime = source.stat().st_mtime + 5
    os.utime(source, (mtime, mtime))
    assert (await engine.run(task, target))['uploaded'] == 0
    assert db.records((task.id, target.signature))['data']['local_mtime'] == source.stat().st_mtime
    (target.root / 'data').unlink()
    task.verify_remote = True
    assert (await engine.run(task, target))['uploaded'] == 1


async def test_unreadable_file_does_not_stop_queue(setup, monkeypatch):
    task, db, target = setup
    locked = task.source / 'locked'
    locked.write_bytes(b'locked')
    (task.source / 'good').write_bytes(b'good')
    original_open = Path.open

    def open_file(path, *args, **kwargs):
        if path == locked:
            raise PermissionError('locked by another process')
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', open_file)
    assert await SyncEngine(db).run(task, target) == {'uploaded': 1, 'failed': 1, 'missing': 0}
    assert set(db.records((task.id, target.signature))) == {'good'}


@pytest.mark.parametrize('root', ['', '.', '/', '..', 'foo/../bar', 'C:/data'])
async def test_delete_guard(setup, root):
    with pytest.raises(ValueError):
        await setup[2].delete(root)
