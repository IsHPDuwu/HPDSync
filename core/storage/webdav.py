import asyncio
from pathlib import PurePosixPath
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree

import httpx
from loguru import logger

from .base import StorageBackend, relative, temporary


class OpenListWebDAV(StorageBackend):
    def __init__(self, url, user, password, *, target='', transport=None, unsafe_fallback=False):
        endpoint = httpx.URL(url)
        if endpoint.scheme not in ('http', 'https') or not endpoint.host or endpoint.userinfo or endpoint.query or endpoint.fragment:
            raise ValueError('Expected an HTTP(S) WebDAV base URL without credentials or query')
        self.endpoint = str(endpoint).rstrip('/') + '/'
        self.base = self.endpoint
        self.target = target
        if target:
            self.base += quote(relative(target), safe='/') + '/'
        super().__init__(f'webdav:{self.base}:{user}')
        self.client = httpx.AsyncClient(auth=(user, password), follow_redirects=False,
                                        timeout=httpx.Timeout(30, read=300, write=300), transport=transport)
        self.directories = set()
        self.mkdir_lock = asyncio.Lock()
        self.unsafe_fallback = unsafe_fallback

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.client.aclose()

    def url(self, rel='', *, directory=False):
        return self.base + (quote(relative(rel), safe='/') + ('/' if directory else '') if rel else '')

    async def request(self, method, rel='', *, directory=False, allowed=(), body=None, absolute_url=None, **kwargs):
        # Do not replay non-idempotent MOVE after an ambiguous transport failure.
        attempts = 1 if method == 'MOVE' else 3
        for attempt in range(attempts):
            try:
                response = await self.client.request(method, absolute_url or self.url(rel, directory=directory),
                                                     content=body() if body else None, **kwargs)
                if response.status_code in allowed:
                    return response
                response.raise_for_status()
                return response
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                if attempt + 1 == attempts or (isinstance(exc, httpx.HTTPStatusError)
                        and exc.response.status_code not in (408, 429, 500, 502, 503, 504)):
                    raise
                await asyncio.sleep(0.25 * 2 ** attempt)

    async def options(self):
        return (await self.request('OPTIONS')).headers.get('DAV', '')

    async def ensure_target(self):
        if self.target:
            parts = relative(self.target).split('/')
            for i in range(1, len(parts) + 1):
                url = self.endpoint + quote('/'.join(parts[:i]), safe='/') + '/'
                await self.request('MKCOL', absolute_url=url, allowed=(405,))

    async def mkdir(self, rel):
        if not rel:
            return
        parts = relative(rel).split('/')
        async with self.mkdir_lock:
            for i in range(1, len(parts) + 1):
                path = '/'.join(parts[:i])
                if path not in self.directories:
                    await self.request('MKCOL', path, directory=True, allowed=(405,))
                    self.directories.add(path)

    async def listing(self, rel=''):
        response = await self.request('PROPFIND', rel, directory=True, headers={'Depth': '1'})
        root = ElementTree.fromstring(response.content)
        for node in root.iter():
            if node.tag.startswith('{DAV:}'):
                node.tag = node.tag.removeprefix('{DAV:}')
        own = unquote(urlsplit(self.url(rel, directory=True)).path).rstrip('/')
        results = {}
        for item in root.findall('response'):
            path = unquote(urlsplit(item.findtext('href', '')).path).rstrip('/')
            prefix = own + '/'
            name = path.removeprefix(prefix)
            if not path.startswith(prefix) or not name or '/' in name:
                continue
            props = {}
            for group in item.findall('propstat'):
                if (group.findtext('status', '').split() or [''])[1:2] == ['200']:
                    props.update({node.tag: node for node in group.findall('prop/*')})
            kind = props.get('resourcetype')
            length = props.get('getcontentlength')
            results[name] = (kind is not None and kind.find('collection') is not None,
                             int(length.text) if length is not None and length.text else None)
        return results

    async def size(self, rel):
        response = await self.request('HEAD', relative(rel), allowed=(404, 405, 501))
        value = response.headers.get('Content-Length')
        if response.is_success and value is not None:
            return int(value)
        path = PurePosixPath(rel)
        parent = path.parent.as_posix()
        try:
            entry = (await self.listing('' if parent == '.' else parent)).get(path.name)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return None
            raise
        return entry[1] if entry and not entry[0] else None

    async def _put(self, source, rel):
        size = source.stat().st_size

        async def chunks():
            with source.open('rb') as stream:
                while chunk := await asyncio.to_thread(stream.read, 1024 * 1024):
                    yield chunk

        await self.request('PUT', rel, body=chunks, headers={'Content-Length': str(size)})

    async def move(self, source, destination):
        parent = PurePosixPath(relative(destination)).parent.as_posix()
        await self.mkdir('' if parent == '.' else parent)
        await self.request('MOVE', relative(source), headers={
            'Destination': self.url(destination), 'Overwrite': 'T',
        })

    async def upload(self, source, rel):
        temp = temporary(rel)
        parent = PurePosixPath(rel).parent.as_posix()
        await self.mkdir('' if parent == '.' else parent)
        cleanup = True
        unsupported = (400, 403, 405, 501)
        try:
            await self._put(source, temp)
            try:
                await self.move(temp, rel)
            except httpx.HTTPStatusError as exc:
                if not self.unsafe_fallback or exc.response.status_code not in unsupported:
                    raise
                logger.warning('Non-atomic WebDAV replacement enabled for {}', rel)
                await self.delete(rel)
                try:
                    await self.move(temp, rel)
                except httpx.HTTPStatusError as retry:
                    if retry.response.status_code not in unsupported:
                        raise
                    await self.delete(temp)
                    await self._put(source, rel)
            cleanup = False
        finally:
            if cleanup:
                try:
                    await self.delete(temp)
                except httpx.HTTPError as exc:
                    logger.warning('Cannot remove temporary WebDAV object {}: {}', temp, exc)

    async def delete(self, rel, *, directory=False):
        if rel in ('', '.', '/'):
            raise ValueError('Refusing to delete target root')
        await self.request('DELETE', relative(rel), directory=directory, allowed=(404,))
        if directory:
            self.directories = {p for p in self.directories if p != rel and not p.startswith(rel + '/')}

    async def prune(self, rel):
        # WebDAV DELETE on a collection can be recursive. Never use it for
        # opportunistic pruning: PROPFIND cannot guarantee it stays empty.
        relative(rel)
