from hashlib import sha256
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .storage.base import relative

DEFAULT_WEBDAV = 'default-webdav'


class Task(BaseModel):
    id: str
    source: Path
    exclusions: list[str] = Field(default_factory=list)
    delete_policy: Literal['keep', 'trash', 'mirror'] = 'keep'
    strict_hash: bool = False
    verify_remote: bool = False


class Settings(BaseModel):
    allow_mirror_delete: bool = False
    allow_non_atomic_webdav_replace: bool = False
    concurrency: int = Field(default=4, ge=1, le=32)


class StorageEndpoint(BaseModel):
    id: str = Field(pattern=r'^[a-z0-9-]+$')
    name: str = Field(min_length=1)
    backend: Literal['local', 'webdav']
    root: Path | None = None

    @model_validator(mode='after')
    def check_root(self):
        if self.backend == 'local' and (self.root is None or not self.root.is_absolute()):
            raise ValueError('Local endpoint root must be an absolute directory path')
        if self.backend == 'webdav' and self.root is not None:
            raise ValueError('WebDAV endpoint URL belongs in .env, not the local root field')
        return self

    def env_keys(self):
        prefix = 'WEBDAV' if self.id == DEFAULT_WEBDAV else f'WEBDAV_{self.id.replace("-", "_").upper()}'
        return tuple(f'{prefix}_{suffix}' for suffix in ('URL', 'USER', 'PASS'))


class BackupTask(Task):
    name: str = Field(min_length=1)
    endpoint_id: str = Field(min_length=1)
    subdirectory: str = ''
    interval_minutes: int = Field(default=0, ge=0, le=10080)
    watch_enabled: bool = False

    @field_validator('subdirectory')
    @classmethod
    def check_subdirectory(cls, value):
        return relative(value) if value else ''


class Config(BaseModel):
    endpoints: list[StorageEndpoint] = Field(default_factory=lambda: [
        StorageEndpoint(id=DEFAULT_WEBDAV, name='OpenList', backend='webdav')
    ])
    tasks: list[BackupTask] = Field(default_factory=list)
    settings: Settings = Field(default_factory=Settings)

    @model_validator(mode='before')
    @classmethod
    def migrate_legacy(cls, data):
        if not isinstance(data, dict) or 'endpoints' in data:
            return data
        endpoints = {DEFAULT_WEBDAV: StorageEndpoint(id=DEFAULT_WEBDAV, name='OpenList', backend='webdav')}

        def local_endpoint(destination):
            root = Path(destination).absolute()
            endpoint_id = 'local-' + sha256(root.as_posix().encode('utf-8')).hexdigest()[:24]
            endpoints[endpoint_id] = StorageEndpoint(id=endpoint_id, name=str(root), backend='local', root=root)
            return endpoint_id

        settings = data.get('settings', {})
        default = settings.get('default_destination') if isinstance(settings, dict) else None
        if default:
            local_endpoint(default)
        tasks = []
        for task in data.get('tasks', []):
            if isinstance(task, dict) and 'endpoint_id' not in task:
                destination = task['destination']
                if task.get('backend') == 'webdav':
                    task = {**task, 'endpoint_id': DEFAULT_WEBDAV, 'subdirectory': destination}
                else:
                    task = {**task, 'endpoint_id': local_endpoint(destination)}
            tasks.append(task)
        return {**data, 'endpoints': list(endpoints.values()), 'tasks': tasks}

    @model_validator(mode='after')
    def check_bindings(self):
        endpoints = {endpoint.id: endpoint for endpoint in self.endpoints}
        if len(endpoints) != len(self.endpoints):
            raise ValueError('Storage endpoint IDs must be unique')
        for task in self.tasks:
            if task.endpoint_id not in endpoints:
                raise ValueError(f'Task {task.name!r} must reference an existing storage endpoint')
            if endpoints[task.endpoint_id].backend == 'webdav' and not task.subdirectory:
                raise ValueError(f'Task {task.name!r} requires a WebDAV subdirectory')
        return self

    def endpoint(self, endpoint_id):
        return next((endpoint for endpoint in self.endpoints if endpoint.id == endpoint_id), None)
