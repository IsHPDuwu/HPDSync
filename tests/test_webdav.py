from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from dotenv import dotenv_values

from core.storage.webdav import OpenListWebDAV


async def test_mock_protocol(workspace):
    source = workspace / 'data'
    source.write_bytes(b'hello')
    requests = []

    async def handler(request):
        requests.append(request)
        if request.method == 'MKCOL':
            return httpx.Response(405)
        if request.method == 'PUT':
            assert await request.aread() == b'hello'
            assert 'Expect' not in request.headers
        if request.method == 'MOVE':
            assert request.headers['Destination'] == 'https://dav.example/dav/a%20b/%23%26.txt'
            assert request.headers['Overwrite'] == 'T'
        if request.method == 'PROPFIND':
            assert request.headers['Depth'] == '1'
            return httpx.Response(207, text='''<D:multistatus xmlns:D="DAV:">
              <D:response><D:href>/dav/a%20b/</D:href></D:response>
              <D:response><D:href>/dav/a%20b/%23%26.txt</D:href><D:propstat>
              <D:prop><D:getcontentlength>5</D:getcontentlength></D:prop>
              <D:status>HTTP/1.1 200 OK</D:status></D:propstat></D:response></D:multistatus>''')
        return httpx.Response(201)

    async with OpenListWebDAV('https://dav.example/dav', 'u', 'p',
                              transport=httpx.MockTransport(handler)) as dav:
        await dav.upload(source, 'a b/#&.txt')
        await dav.mkdir('a b')
        assert await dav.listing('a b') == {'#&.txt': (False, 5)}
        for rel in ('', '/', '.', '../other'):
            with pytest.raises(ValueError):
                await dav.delete(rel)
    assert [item.method for item in requests] == ['MKCOL', 'PUT', 'MOVE', 'PROPFIND']


@pytest.mark.parametrize('enabled', [False, True])
async def test_unsupported_move_fallback_is_opt_in(workspace, enabled):
    source = workspace / 'source'
    source.write_bytes(b'new')
    objects = {'file': b'old'}

    async def handler(request):
        name = request.url.path.rsplit('/', 1)[1]
        if request.method == 'MOVE':
            return httpx.Response(405)
        if request.method == 'DELETE':
            return httpx.Response(204 if objects.pop(name, None) is not None else 404)
        assert request.method == 'PUT'
        objects[name] = await request.aread()
        return httpx.Response(201)

    async with OpenListWebDAV('https://dav.example/dav', 'u', 'p', unsafe_fallback=enabled,
                              transport=httpx.MockTransport(handler)) as dav:
        if enabled:
            await dav.upload(source, 'file')
        else:
            with pytest.raises(httpx.HTTPStatusError):
                await dav.upload(source, 'file')
    assert objects == {'file': b'new' if enabled else b'old'}


@pytest.mark.live
async def test_openlist_protocol(workspace):
    env = dotenv_values(Path(__file__).resolve().parents[1] / '.env', encoding='utf-8', interpolate=False)
    if not all(env.get(key) for key in ('WEBDAV_URL', 'WEBDAV_USER', 'WEBDAV_PASS')):
        pytest.skip('Missing OpenList credentials in .env')
    prefix = 'agent_e2e_run_' + uuid4().hex
    first = f'{prefix}/\u6d4b\u8bd5 #&/nested'
    second = f'{prefix}/archive'
    filename = '\u5907\u4efd #&.bin'
    src = workspace / 'source'
    src.write_bytes(b'0123456789' * 120000)
    async with OpenListWebDAV(env['WEBDAV_URL'], env['WEBDAV_USER'], env['WEBDAV_PASS'],
                              unsafe_fallback=True) as dav:
        assert await dav.options()
        await dav.request('MKCOL', prefix, directory=True)
        try:
            await dav.mkdir(first)
            await dav.mkdir(second)
            dav.directories.clear()
            await dav.mkdir(first)
            path, destination = f'{first}/{filename}', f'{second}/{filename}'
            await dav.upload(src, path)
            await dav.upload(src, path)
            assert (await dav.listing(first))[filename] == (False, src.stat().st_size)
            assert set(await dav.listing(first)) == {filename}
            assert await dav.size(path) == src.stat().st_size
            assert (await dav.request('GET', path)).content == src.read_bytes()
            await dav.upload(src, destination)
            try:
                await dav.move(path, destination)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code not in (400, 403, 405, 501):
                    raise
                # The test is scoped to temporary data when overwrite is unavailable.
                await dav.delete(destination)
                try:
                    await dav.move(path, destination)
                except httpx.HTTPStatusError as retry:
                    if retry.response.status_code not in (400, 403, 405, 501):
                        raise
                    await dav.upload(src, destination)
            assert (await dav.request('GET', destination)).content == src.read_bytes()
            await dav.delete(destination)
            await dav.delete(path)
            assert await dav.size(destination) is None
            await dav.delete(first, directory=True)
            for rel in ('', '.', '/'):
                with pytest.raises(ValueError):
                    await dav.delete(rel)
        finally:
            await dav.delete(prefix, directory=True)
