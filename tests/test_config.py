import pytest
from pydantic import ValidationError

from core.config import DEFAULT_WEBDAV, Config


def test_old_tasks_keep_their_destinations(tmp_path):
    source, target = tmp_path / 'source', tmp_path / 'target'
    config = Config.model_validate({'tasks': [
        {'id': 'local', 'name': 'Local', 'source': source, 'destination': str(target)},
        {'id': 'remote', 'name': 'Remote', 'source': source, 'backend': 'webdav', 'destination': 'backup/sub'},
    ]})
    local, remote = config.tasks
    assert local.id == 'local' and config.endpoint(local.endpoint_id).root == target
    assert local.subdirectory == ''
    assert local.watch_enabled is False and remote.watch_enabled is False
    assert remote.id == 'remote' and remote.endpoint_id == DEFAULT_WEBDAV
    assert remote.subdirectory == 'backup/sub'
    assert config.endpoint(DEFAULT_WEBDAV).env_keys() == ('WEBDAV_URL', 'WEBDAV_USER', 'WEBDAV_PASS')
    assert Config.model_validate_json(config.model_dump_json()) == config


@pytest.mark.parametrize(('endpoint_id', 'subdirectory'), [
    ('missing', 'backup'), (DEFAULT_WEBDAV, ''), (DEFAULT_WEBDAV, '../escape'),
    (DEFAULT_WEBDAV, '/absolute'), (DEFAULT_WEBDAV, 'a/../../escape'),
])
def test_reject_invalid_bindings(tmp_path, endpoint_id, subdirectory):
    with pytest.raises(ValidationError):
        Config.model_validate({'endpoints': Config().endpoints, 'tasks': [{
            'id': 'task', 'name': 'Test', 'source': tmp_path,
            'endpoint_id': endpoint_id, 'subdirectory': subdirectory,
        }]})
