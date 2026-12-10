import asyncio
import errno
import os
import shutil
from pathlib import Path, PurePosixPath, PureWindowsPath

from .base import StorageBackend, relative, temporary


class LocalStorage(StorageBackend):
    def __init__(self, root):
        self.root = Path(root).resolve()
        super().__init__('local:' + os.path.normcase(self.root.as_posix()))

    def _path(self, rel):
        rel = relative(rel)
        if os.name == 'nt':
            is_reserved = getattr(os.path, 'isreserved', lambda part: PureWindowsPath(part).is_reserved())
            if any(part.endswith((' ', '.')) or ':' in part or is_reserved(part) for part in rel.split('/')):
                raise ValueError(f'Unsafe Windows target path: {rel!r}')
        path = self.root / rel
        for component in [path, *path.parents]:
            if component == self.root:
                break
            if component.is_symlink() or component.is_junction():
                raise ValueError(f'Target path contains a link: {rel}')
        if not path.resolve().is_relative_to(self.root):
            raise ValueError(f'Target path escapes its root: {rel}')
        return path

    def directory(self, rel):
        return self._path(rel) if rel else self.root

    async def upload(self, source, rel):
        def copy():
            target = self._path(rel)
            temp = self._path(temporary(rel))
            target.parent.mkdir(parents=True, exist_ok=True)
            with source.open('rb') as incoming:
                outgoing = temp.open('xb')
                try:
                    with outgoing:
                        shutil.copyfileobj(incoming, outgoing, length=1024 * 1024)
                    os.replace(temp, target)
                finally:
                    temp.unlink(missing_ok=True)

        await asyncio.to_thread(copy)

    async def size(self, rel):
        try:
            path = self._path(rel)
            info = await asyncio.to_thread(path.stat)
        except FileNotFoundError:
            return None
        return info.st_size if path.is_file() else None

    async def move(self, source, destination):
        def move():
            src, dst = self._path(source), self._path(destination)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(src, dst)

        await asyncio.to_thread(move)

    async def delete(self, rel, *, directory=False):
        if rel in ('', '.', '/'):
            raise ValueError('Refusing to delete target root')
        path = self._path(rel)
        if directory:
            try:
                await asyncio.to_thread(path.rmdir)
            except FileNotFoundError:
                pass
        else:
            await asyncio.to_thread(path.unlink, missing_ok=True)

    async def prune(self, rel):
        for parent in PurePosixPath(relative(rel)).parents:
            if parent.as_posix() == '.':
                break
            try:
                await self.delete(parent.as_posix(), directory=True)
            except OSError as exc:
                if exc.errno in (errno.ENOTEMPTY, errno.EEXIST):
                    break
                raise
