import asyncio
import threading
import time
from collections import deque
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from uuid import uuid4

from dotenv import dotenv_values, set_key, unset_key
from loguru import logger
from PySide6.QtCore import QObject, Property, Qt, QTimer, QUrl, Signal, Slot

from core.config import BackupTask, Config, Settings, StorageEndpoint
from core.database import Database
from core.engine import SyncEngine
from core.storage.local import LocalStorage
from core.storage.webdav import OpenListWebDAV
from core.watcher import DirectoryWatcher

WATCH_DEBOUNCE_MS = 5000


class AppBridge(QObject):
    configChanged = Signal()
    busyChanged = Signal()
    statusChanged = Signal()
    logHistoryChanged = Signal()
    progressChanged = Signal(int, int)
    completed = Signal(bool, str)
    log = Signal(str)
    _finished = Signal(bool, str)
    _watch_event = Signal(str, int)
    requestQuit = Signal()

    def __init__(self, data: Path, env: Path):
        super().__init__()
        self.data = data.resolve()
        self.data.mkdir(parents=True, exist_ok=True)
        self.env = env.resolve()
        self.path = self.data / 'config.json'
        self.config = Config.model_validate_json(self.path.read_text(encoding='utf-8')) if self.path.exists() else Config()
        self._busy = False
        self._active_task_id = ''
        self._active_task_name = ''
        self._progress_done = 0
        self._progress_total = 0
        self._last_status = ''
        self._last_success = True
        self._log_lines = deque(maxlen=500)
        self._due = {}
        self._watchers = {}
        self._watch_generation = 0
        self._pending_reruns = {}
        self._finished.connect(self._on_finished)
        self._watch_event.connect(self._on_watch_event, Qt.ConnectionType.QueuedConnection)
        self.progressChanged.connect(self._on_progress, Qt.ConnectionType.QueuedConnection)
        self.log.connect(self._on_log, Qt.ConnectionType.QueuedConnection)
        ready = threading.Event()

        def event_loop():
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            ready.set()
            try:
                self.loop.run_forever()
                self.loop.run_until_complete(self.loop.shutdown_default_executor())
            finally:
                self.loop.close()

        self.thread = threading.Thread(target=event_loop, daemon=True, name='hpdsync-asyncio')
        self.thread.start()
        ready.wait()
        self.sinks = [logger.add(self.data / 'hpdsync.log', encoding='utf-8', rotation='5 MB', retention=3),
                      logger.add(lambda message: self.log.emit(message.rstrip()))]
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._schedule)
        self.timer.start()
        self._refresh_watchers()

    @Property('QVariantList', notify=configChanged)
    def tasks(self):
        return [task.model_dump(mode='json') for task in self.config.tasks]

    @Property('QVariantMap', notify=configChanged)
    def settings(self):
        return self.config.settings.model_dump()

    @Property('QVariantList', notify=configChanged)
    def endpoints(self):
        env = self._env()
        endpoints = []
        for endpoint in self.config.endpoints:
            item = endpoint.model_dump(mode='json')
            if endpoint.backend == 'webdav':
                url, user, password = endpoint.env_keys()
                item.update(webdav_url=env.get(url) or '', webdav_user=env.get(user) or '',
                            has_password=bool(env.get(password)))
            endpoints.append(item)
        return endpoints

    def _env(self):
        return dotenv_values(self.env, encoding='utf-8', interpolate=False)

    def _write_env(self, updates=(), remove=()):
        with NamedTemporaryFile(dir=self.env.parent, delete=False) as stream:
            pending = Path(stream.name)
        try:
            if self.env.exists():
                pending.write_bytes(self.env.read_bytes())
            for key, value in updates:
                set_key(pending, key, value, encoding='utf-8')
            for key in remove:
                unset_key(pending, key, encoding='utf-8')
            pending.replace(self.env)
        finally:
            pending.unlink(missing_ok=True)

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(str, notify=busyChanged)
    def activeTaskId(self):
        return self._active_task_id

    @Property(str, notify=busyChanged)
    def activeTaskName(self):
        return self._active_task_name

    @Property(int, notify=statusChanged)
    def progressDone(self):
        return self._progress_done

    @Property(int, notify=statusChanged)
    def progressTotal(self):
        return self._progress_total

    @Property(str, notify=statusChanged)
    def lastStatus(self):
        return self._last_status

    @Property(bool, notify=statusChanged)
    def lastSuccess(self):
        return self._last_success

    @Property('QStringList', notify=logHistoryChanged)
    def logLines(self):
        return list(self._log_lines)

    @Property(str, constant=True)
    def dataDir(self):
        return str(self.data)

    @Slot(int, int)
    def _on_progress(self, done, total):
        self._progress_done = done
        self._progress_total = total
        self.statusChanged.emit()

    @Slot(str)
    def _on_log(self, line):
        self._log_lines.append(line)
        self.logHistoryChanged.emit()

    @Slot()
    def clearLogs(self):
        self._log_lines.clear()
        self.logHistoryChanged.emit()

    @Slot(str, result=str)
    def chooseDirectory(self, initial=''):
        from PySide6.QtWidgets import QFileDialog
        start = initial.strip() if initial and Path(initial.strip()).exists() else str(Path.home())
        selected = QFileDialog.getExistingDirectory(None, '选择目录', start)
        return selected or ''

    @Slot()
    def openDataDir(self):
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.data)))

    @Slot(str)
    def copyText(self, text):
        from PySide6.QtGui import QGuiApplication
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)

    def _save(self, config):
        pending = self.path.with_suffix('.tmp')
        pending.write_text(config.model_dump_json(indent=2), encoding='utf-8')
        pending.replace(self.path)
        self.config = config
        self._refresh_watchers()
        self.configChanged.emit()

    def _refresh_watchers(self):
        desired = {task.id: (task.source.absolute(), tuple(task.exclusions))
                   for task in self.config.tasks if task.watch_enabled}
        for task_id, (_, _, fingerprint, _) in list(self._watchers.items()):
            if desired.get(task_id) != fingerprint:
                self._close_watcher(task_id)
        for task_id, fingerprint in desired.items():
            if task_id in self._watchers:
                continue
            self._watch_generation += 1
            token = self._watch_generation
            source, rules = fingerprint
            try:
                watcher = DirectoryWatcher(source.resolve(strict=True), rules,
                                           lambda key=task_id, gen=token: self._watch_event.emit(key, gen))
                try:
                    watcher.start()
                except (OSError, RuntimeError):
                    watcher.close()
                    raise
            except (OSError, RuntimeError) as exc:
                logger.warning('Cannot watch source {}: {}', source, exc)
                continue
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setTimerType(Qt.TimerType.PreciseTimer)
            timer.setInterval(WATCH_DEBOUNCE_MS)
            timer.timeout.connect(lambda key=task_id: self._watch_ready(key))
            self._watchers[task_id] = (watcher, timer, fingerprint, token)

    def _close_watcher(self, task_id):
        watcher, timer, _, _ = self._watchers.pop(task_id)
        timer.stop()
        timer.deleteLater()
        self._pending_reruns.pop(task_id, None)
        watcher.close()

    @Slot(str, int)
    def _on_watch_event(self, task_id, token):
        entry = self._watchers.get(task_id)
        if entry and entry[3] == token:
            self._pending_reruns.pop(task_id, None)
            entry[1].start()

    def _watch_ready(self, task_id):
        self._pending_reruns[task_id] = None
        self._schedule()

    def _validate_config(self, **changes):
        config = Config.model_validate({**self.config.model_dump(), **changes})
        sources = [task.source.resolve() for task in config.tasks]
        for task in config.tasks:
            self._destination(task, config.endpoint(task.endpoint_id), sources)
        return config

    def _destination(self, task, endpoint, sources):
        source = task.source.resolve()
        if self.data.is_relative_to(source) or source.is_relative_to(self.data) or self.env.is_relative_to(source):
            raise ValueError('Source must not contain or be inside application state, or contain .env')
        if endpoint.backend == 'local':
            storage = LocalStorage(endpoint.root)
            destination = storage.directory(task.subdirectory)
            if self.data.is_relative_to(destination) or destination.is_relative_to(self.data) or self.env.is_relative_to(destination):
                raise ValueError('Destination must not overlap application state or contain .env')
            if any(destination.is_relative_to(source) or source.is_relative_to(destination) for source in sources):
                raise ValueError('Destination must not overlap any configured source')
            return destination

    @Slot('QVariantMap', result=str)
    def saveEndpoint(self, values):
        try:
            if self._busy:
                return 'Wait for the active backup before editing endpoints'
            current = self.config.endpoint(values.get('id'))
            backend = values.get('backend')
            if current and backend != current.backend:
                return 'Create a new endpoint to change its storage type'
            endpoint = StorageEndpoint.model_validate({
                **values, 'id': current.id if current else uuid4().hex,
                'root': values.get('root') if backend == 'local' else None,
            })
            endpoints = list(self.config.endpoints)
            index = endpoints.index(current) if current else len(endpoints)
            endpoints[index:index + 1] = [endpoint]
            config = self._validate_config(endpoints=endpoints)
            if backend == 'webdav':
                keys = endpoint.env_keys()
                url, user, password = (values.get(field, '') for field in ('webdav_url', 'webdav_user', 'webdav_pass'))
                parsed = urlsplit(url)
                if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username is not None
                        or parsed.query or parsed.fragment):
                    return 'Enter a valid HTTP(S) WebDAV URL without credentials, query, or fragment'
                if not user or not (password or self._env().get(keys[2])):
                    return 'A WebDAV username and password are required'
                if any('\n' in value or '\r' in value for value in (url, user, password)):
                    return 'WebDAV settings must be single-line values'
                self._write_env(zip(keys, (url, user, password) if password else (url, user)))
            self._save(config)
            return ''
        except (ValueError, OSError) as exc:
            return str(exc)

    @Slot(str, result=str)
    def removeEndpoint(self, endpoint_id):
        try:
            if self._busy:
                return 'Wait for the active backup before removing endpoints'
            if any(task.endpoint_id == endpoint_id for task in self.config.tasks):
                return 'Reassign or remove the tasks using this endpoint first'
            endpoint = self.config.endpoint(endpoint_id)
            if endpoint is not None:
                if endpoint.backend == 'webdav' and self.env.exists():
                    env = self._env()
                    self._write_env(remove=[key for key in endpoint.env_keys() if key in env])
                self._save(self.config.model_copy(update={'endpoints': [e for e in self.config.endpoints if e != endpoint]}))
            return ''
        except OSError as exc:
            return str(exc)

    @Slot('QVariantMap', result=str)
    def saveTask(self, values):
        try:
            if not str(values.get('source', '')).strip():
                raise ValueError('Source directory is required')
            task = BackupTask.model_validate({**values, 'id': values.get('id') or uuid4().hex})
            tasks = list(self.config.tasks)
            index = next((i for i, item in enumerate(tasks) if item.id == task.id), len(tasks))
            tasks[index:index + 1] = [task]
            self._save(self._validate_config(tasks=tasks))
            self._due.pop(task.id, None)
            return ''
        except (ValueError, OSError) as exc:
            return str(exc)

    @Slot(str, result=str)
    def removeTask(self, task_id):
        try:
            self._save(self.config.model_copy(update={'tasks': [t for t in self.config.tasks if t.id != task_id]}))
            self._due.pop(task_id, None)
            return ''
        except OSError as exc:
            return str(exc)

    @Slot('QVariantMap', result=str)
    def saveSettings(self, values):
        try:
            settings = Settings.model_validate(values)
            self._save(self.config.model_copy(update={'settings': settings}))
            return ''
        except (ValueError, OSError) as exc:
            return str(exc)

    @Slot(str)
    def runTask(self, task_id):
        task = next((t for t in self.config.tasks if t.id == task_id), None)
        if task is None or self._busy:
            return
        self._pending_reruns.pop(task_id, None)
        self._busy = True
        self._active_task_id = task.id
        self._active_task_name = task.name
        self._progress_done = 0
        self._progress_total = 0
        self.busyChanged.emit()
        self.statusChanged.emit()
        self._due[task.id] = time.monotonic() + task.interval_minutes * 60
        asyncio.run_coroutine_threadsafe(self._run(task, self.config), self.loop)

    def _schedule(self):
        if self._busy:
            return
        if self._pending_reruns:
            self.runTask(next(iter(self._pending_reruns)))
            return
        now = time.monotonic()
        for task in self.config.tasks:
            if task.interval_minutes and now >= self._due.setdefault(task.id, now + task.interval_minutes * 60):
                self.runTask(task.id)
                break

    async def _run(self, task, config):
        try:
            endpoint = config.endpoint(task.endpoint_id)
            destination = self._destination(task, endpoint, [item.source.resolve() for item in config.tasks])
            db = Database(self.data / 'state.sqlite')
            logger.info('Backup started: {}', task.name)
            try:
                engine = SyncEngine(db, config.settings)
                if endpoint.backend == 'local':
                    result = await engine.run(task, LocalStorage(destination), self.progressChanged.emit)
                else:
                    env = self._env()
                    url, user, password = (env.get(key) for key in endpoint.env_keys())
                    if not all((url, user, password)):
                        raise ValueError(f'Configure credentials for {endpoint.name!r} in Settings first')
                    async with OpenListWebDAV(url, user, password, target=task.subdirectory,
                                              unsafe_fallback=config.settings.allow_non_atomic_webdav_replace) as target:
                        await target.ensure_target()
                        result = await engine.run(task, target, self.progressChanged.emit)
            finally:
                db.close()
            message = f"Uploaded {result['uploaded']} | skipped with errors {result['failed']} | missing {result['missing']}"
            logger.info(message)
            self._finished.emit(not result['failed'], message)
        except Exception as exc:
            logger.error('Backup failed: {}', exc)
            self._finished.emit(False, str(exc))

    @Slot(bool, str)
    def _on_finished(self, success, message):
        self._busy = False
        self._active_task_id = ''
        self._active_task_name = ''
        self._last_success = success
        self._last_status = message
        self.busyChanged.emit()
        self.statusChanged.emit()
        self.completed.emit(success, message)
        self._schedule()

    @Slot()
    def quit(self):
        if self._busy:
            logger.warning('Wait for the active backup before quitting')
        else:
            self.requestQuit.emit()

    def shutdown(self):
        self.timer.stop()
        for task_id in list(self._watchers):
            self._close_watcher(task_id)
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join()
        for sink in self.sinks:
            logger.remove(sink)
