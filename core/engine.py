import asyncio
from datetime import date
from enum import Enum, auto
from hashlib import file_digest

from loguru import logger

from .config import Settings
from .scanner import excluded, exclusions, scan
from .storage.local import LocalStorage


class Action(Enum):
    SKIP = auto()
    UPLOAD_NEW = auto()
    REPLACE = auto()


class DeletionCircuitBreaker(RuntimeError):
    pass


def decide_file_action(stat, record, digest=None):
    if record is None:
        return Action.UPLOAD_NEW
    if record['file_size'] != stat.st_size:
        return Action.REPLACE
    if abs(stat.st_mtime - record['local_mtime']) > 2 and (
        digest is None or digest != record['sha256']
    ):
        return Action.REPLACE
    return Action.SKIP


def hash_file(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


class SyncEngine:
    def __init__(self, database, settings=None):
        self.database = database
        self.settings = settings or Settings()
        self.lock = asyncio.Lock()

    async def run(self, task, target, progress=lambda *_: None):
        async with self.lock:
            return await self._run(task, target, progress)

    async def _run(self, task, target, progress):
        root = task.source.resolve(strict=True)
        if not root.is_dir():
            raise NotADirectoryError(root)
        if isinstance(target, LocalStorage) and (
            target.root.is_relative_to(root) or root.is_relative_to(target.root)
        ):
            raise ValueError('Source and target must not overlap')
        key = task.id, target.signature
        spec = exclusions(task.exclusions)
        files, uncertain = await asyncio.to_thread(scan, root, spec)
        records = self.database.records(key)
        policy = task.delete_policy
        if policy == 'mirror' and not self.settings.allow_mirror_delete:
            logger.warning('Mirror deletion is disabled globally; retaining target files')
            policy = 'keep'
        active = {rel for rel, row in records.items() if not row['local_deleted'] and not excluded(spec, rel)}
        missing = {rel for rel in active - files.keys() if not any(
            prefix == '.' or rel == prefix or rel.startswith(prefix + '/') for prefix in uncertain
        )}
        if policy != 'keep' and len(active) >= 10 and len(missing) * 2 > len(active):
            logger.critical('Deletion circuit breaker: {}/{} files missing', len(missing), len(active))
            raise DeletionCircuitBreaker('More than half of active source files are missing')

        done = uploaded = failed = 0
        queue = iter(files.items())
        progress(0, len(files))

        async def worker():
            nonlocal done, uploaded, failed
            for rel, stat in queue:
                source = root / rel
                record = records.get(rel)
                try:
                    digest = await asyncio.to_thread(hash_file, source) if task.strict_hash and (
                        record is None or record['sha256'] is None or record['file_size'] != stat.st_size
                        or abs(stat.st_mtime - record['local_mtime']) > 2
                    ) else record['sha256'] if task.strict_hash and record else None
                    action = decide_file_action(stat, record, digest)
                    if task.verify_remote:
                        size = await target.size(rel)
                        if size is None:
                            action = Action.UPLOAD_NEW
                        elif size != stat.st_size:
                            action = Action.REPLACE
                        elif record is None:
                            action = Action.SKIP
                    if action is not Action.SKIP:
                        await target.upload(source, rel)
                        uploaded += 1
                    if action is not Action.SKIP or record is None or record['local_deleted'] or (
                        digest is not None and (digest != record['sha256'] or stat.st_mtime != record['local_mtime'])
                    ):
                        current = source.stat()
                        if (current.st_mtime_ns, current.st_size) != (stat.st_mtime_ns, stat.st_size):
                            raise OSError('Source changed while syncing; will retry next run')
                        self.database.save(key, rel, stat, digest)
                except OSError as exc:
                    failed += 1
                    logger.warning('Skipping {}: {}', rel, exc)
                finally:
                    done += 1
                    progress(done, len(files))

        async with asyncio.TaskGroup() as group:
            for _ in range(min(self.settings.concurrency, len(files))):
                group.create_task(worker())
        for rel in sorted(missing):
            if policy == 'mirror':
                await target.delete(rel)
            elif policy == 'trash':
                await target.move(rel, f'_trash/{date.today().isoformat()}/{rel}')
            self.database.deleted(key, rel, policy == 'keep')
            if policy == 'mirror':
                await target.prune(rel)
        return {'uploaded': uploaded, 'failed': failed, 'missing': len(missing)}
