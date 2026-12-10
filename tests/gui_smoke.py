import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from dotenv import dotenv_values

from bridge.app_bridge import AppBridge
from main import ROOT, create_window, release_window


def main(silent):
    app = QApplication([sys.argv[0]])
    app.setApplicationName('HPDSync smoke')
    app.setQuitOnLastWindowClosed(False)
    src_workspace = ROOT / 'test_workspace' / 'src'
    src_workspace.mkdir(parents=True, exist_ok=True)
    try:
        with TemporaryDirectory(dir=src_workspace) as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            (source / 'test.txt').write_text('backup', encoding='utf-8')
            target = root / 'destination'
            bridge = AppBridge(root / 'state', root / '.env')
            try:
                rin, tray = create_window(app, bridge, silent)
                assert rin.root_window.isVisible() != silent
                for name in ('A', 'B'):
                    assert not bridge.saveEndpoint({'name': name, 'backend': 'local', 'root': str(target / name)})
                for name in ('dav-a', 'dav-b'):
                    assert not bridge.saveEndpoint({'name': name, 'backend': 'webdav',
                                                    'webdav_url': f'https://{name}.example/dav',
                                                    'webdav_user': name, 'webdav_pass': f'secret-{name}'})
                endpoints = {item['name']: item for item in bridge.endpoints}
                for name in ('dav-a', 'dav-b'):
                    item = endpoints[name]
                    assert 'webdav_pass' not in item and item['has_password']
                    keys = bridge.config.endpoint(item['id']).env_keys()
                    env = dotenv_values(root / '.env', encoding='utf-8')
                    assert tuple(env[key] for key in keys) == (f'https://{name}.example/dav', name, f'secret-{name}')
                assert 'secret-' not in bridge.path.read_text(encoding='utf-8')
                endpoint = endpoints['dav-a']
                removed_keys = bridge.config.endpoint(endpoint['id']).env_keys()
                retained_keys = bridge.config.endpoint(endpoints['dav-b']['id']).env_keys()
                assert not bridge.saveEndpoint({**endpoint, 'name': 'Renamed DAV'})
                assert dotenv_values(root / '.env', encoding='utf-8')[removed_keys[2]] == 'secret-dav-a'
                assert not bridge.removeEndpoint(endpoint['id'])
                env = dotenv_values(root / '.env', encoding='utf-8')
                assert not set(removed_keys).intersection(env)
                assert set(retained_keys) <= env.keys()
                progress = []
                bridge.progressChanged.connect(lambda done, total: progress.append((done, total)))
                task = {'name': 'Smoke', 'source': str(source), 'endpoint_id': endpoints['A']['id'],
                        'subdirectory': 'nested/backup'}
                error = bridge.saveTask(task)
                assert not error, error
                task_id = bridge.tasks[0]['id']
                assert bridge.removeEndpoint(endpoints['A']['id'])
                results = []

                def finish(ok, message):
                    if not ok or 'Uploaded 1' not in message:
                        print(message, file=sys.stderr)
                        app.exit(1)
                        return
                    results.append(message)
                    if len(results) == 1:
                        error = bridge.saveTask({**task, 'id': task_id, 'endpoint_id': endpoints['B']['id']})
                        if error:
                            print(error, file=sys.stderr)
                            app.exit(1)
                            return
                        bridge.runTask(task_id)
                    else:
                        app.exit(0 if progress == [(0, 1), (1, 1)] * 2 else 1)

                bridge.completed.connect(finish)
                QTimer.singleShot(0, lambda: bridge.runTask(task_id))
                QTimer.singleShot(15000, lambda: app.exit(2))
                result = app.exec()
                assert not rin._qml_warnings, rin._qml_warnings
                assert result == 0, result
                assert rin.root_window.isVisible() != silent
                for name in ('A', 'B'):
                    assert (target / name / 'nested/backup/test.txt').read_text(encoding='utf-8') == 'backup'
            finally:
                if 'rin' in locals():
                    release_window(rin, tray)
                bridge.shutdown()
    finally:
        for path in (src_workspace, src_workspace.parent):
            try:
                path.rmdir()
            except OSError:
                pass
    return 0


if __name__ == '__main__':
    raise SystemExit(main('--silent' in sys.argv))
