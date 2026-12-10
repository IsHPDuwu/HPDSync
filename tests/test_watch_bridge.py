import asyncio
import time
from threading import Event

import pytest

QtCore = pytest.importorskip('PySide6.QtCore')

from bridge.app_bridge import AppBridge, WATCH_DEBOUNCE_MS


def wait_for(predicate, milliseconds):
    loop = QtCore.QEventLoop()
    timer = QtCore.QTimer()
    timer.setInterval(10)
    timer.timeout.connect(lambda: loop.quit() if predicate() else None)
    deadline = QtCore.QTimer()
    deadline.setSingleShot(True)
    deadline.timeout.connect(loop.quit)
    timer.start()
    deadline.start(milliseconds)
    if not predicate():
        loop.exec()
    return predicate()


def test_watch_debounce_pending_rerun_and_cleanup(workspace, monkeypatch):
    app = QtCore.QCoreApplication.instance() or QtCore.QCoreApplication([])
    source = workspace / 'source'
    source.mkdir()
    target = workspace / 'target'
    bridge = AppBridge(workspace / 'state', workspace / '.env')
    gate = Event()
    started = []
    completed = []
    original_run = bridge._run

    async def run(task, config):
        started.append(time.monotonic())
        if len(started) == 1:
            assert await asyncio.to_thread(gate.wait, 20)
        await original_run(task, config)

    monkeypatch.setattr(bridge, '_run', run)
    bridge.completed.connect(lambda ok, message: completed.append(ok))
    try:
        assert not bridge.saveEndpoint({'name': 'Local', 'backend': 'local', 'root': str(target)})
        task = {'name': 'Watch', 'source': str(source), 'endpoint_id': bridge.endpoints[-1]['id'],
                'watch_enabled': True, 'exclusions': ['ignored/']}
        assert not bridge.saveTask(task)
        task_id = bridge.tasks[0]['id']
        watcher, timer, _, _ = bridge._watchers[task_id]
        assert timer.interval() == WATCH_DEBOUNCE_MS == 5000
        (source / 'ignored').mkdir()
        (source / 'ignored' / 'noise').touch()
        (source / 'noise.tmp').touch()
        assert not wait_for(timer.isActive, 300)

        (source / 'first').touch()
        assert wait_for(timer.isActive, 1000)
        assert not wait_for(lambda: bool(started), 300)
        changed_at = time.monotonic()
        (source / 'second').touch()
        assert wait_for(lambda: bool(started), 6500)
        assert started[0] - changed_at >= 4.99

        (source / 'third').touch()
        assert wait_for(timer.isActive, 1000)
        (source / 'fourth').touch()
        assert wait_for(lambda: task_id in bridge._pending_reruns, 6500)
        assert len(started) == 1 and not completed
        gate.set()
        assert wait_for(lambda: len(completed) == 2, 4000)
        assert completed == [True, True]
        assert sorted(path.name for path in target.iterdir()) == ['first', 'fourth', 'second', 'third']

        (source / 'cancelled').touch()
        assert wait_for(timer.isActive, 1000)
        assert not bridge.saveTask({**task, 'id': task_id, 'watch_enabled': False})
        assert not watcher.observer.is_alive()
        assert not bridge._watchers and not bridge._pending_reruns
        assert not (target / 'cancelled').exists()
        assert not bridge.saveTask({**task, 'id': task_id})
        active_watcher = bridge._watchers[task_id][0]
    finally:
        gate.set()
        bridge.shutdown()
    assert not active_watcher.observer.is_alive()
    app.processEvents()
