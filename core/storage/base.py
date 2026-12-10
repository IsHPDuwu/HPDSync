from abc import ABC, abstractmethod
from hashlib import sha256
from pathlib import PurePosixPath, PureWindowsPath
from uuid import uuid4


def relative(path):
    parts = path.split('/')
    if not path or '\\' in path or any(
        part in ('', '.', '..') or PureWindowsPath(part).drive for part in parts
    ):
        raise ValueError(f'Unsafe relative path: {path!r}')
    return PurePosixPath(path).as_posix()


def temporary(path):
    return f'{relative(path)}.tmp_{uuid4().hex[:8]}'


class StorageBackend(ABC):
    def __init__(self, endpoint):
        self.signature = sha256(endpoint.encode('utf-8')).hexdigest()[:16]

    @abstractmethod
    async def upload(self, source, rel): ...

    @abstractmethod
    async def size(self, rel): ...

    @abstractmethod
    async def move(self, source, destination): ...

    @abstractmethod
    async def delete(self, rel, *, directory=False): ...

    @abstractmethod
    async def prune(self, rel): ...
