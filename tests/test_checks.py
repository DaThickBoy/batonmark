import json
import sys

import pytest
from batonmark import checks

ID = 'sha256:' + 'a' * 64


def test_success_and_privacy(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('PRIVATE_SECRET', 'secret-value')
    code = "import os,sys; print('secret-output'); sys.exit(9 if 'PRIVATE_SECRET' in os.environ else 0)"
    check, failure = checks.run(tmp_path, [sys.executable, '-c', code], 'unit test', ID)
    assert failure is None and check['exit_code'] == 0 and check['level'] == 'observed'
    assert 'secret' not in json.dumps(check) and not any(capsys.readouterr())


def test_nonzero(tmp_path):
    check, failure = checks.run(tmp_path, [sys.executable, '-c', 'raise SystemExit(4)'], 'test', ID)
    assert check['exit_code'] == 4
    assert failure == {'stage': 'check', 'error_class': 'nonzero_exit'}


def test_timeout(tmp_path):
    check, failure = checks.run(tmp_path, [sys.executable, '-c', 'import time; time.sleep(3)'], 'test', ID, timeout=0.1)
    assert check is None and failure['error_class'] == 'timeout'


def test_denied(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise PermissionError('private text')
    monkeypatch.setattr(checks.subprocess, 'run', denied)
    check, failure = checks.run(tmp_path, ['any'], 'test', ID)
    assert check is None and failure == {'stage': 'check', 'error_class': 'permission_denied'}


def test_launch_error(tmp_path):
    check, failure = checks.run(tmp_path, ['nonexistent-command-test'], 'test', ID)
    assert check is None and failure['error_class'] == 'launch_error'


@pytest.mark.parametrize('name', ['', '../private', 'private\ntext'])
def test_invalid_name(tmp_path, name):
    with pytest.raises(ValueError):
        checks.run(tmp_path, [sys.executable], name, ID)
