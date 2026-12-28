import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('release', Path(__file__).resolve().parents[1] / 'tools' / 'release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


def test_approved_paths():
    assert release.approved('src/batonmark/main.py')
    for path in ('.github/workflows/test.yml', '.github/ISSUE_TEMPLATE/bug_report.yml', '.github/pull_request_template.md', 'CODE_OF_CONDUCT.md'):
        assert release.approved(path)
    for path in ('AGENTS.md', 'docs/PLAN.md', 'src/batonmark/../../secret', '/docs/a', 'docs\\secret', '.codex/private', '.github/private.md'):
        assert not release.approved(path)


@pytest.mark.parametrize('name,data', [('ok.txt', b'contact example' + b'@' + b'example.com'), ('../secret', b'ok'), ('ok.txt', b'LOCAL-SECRET'), ('docs/AGENTS.md', b'ok')])
def test_scan_rejects_private_content(name, data):
    with pytest.raises(ValueError):
        release.scan(name, data, [b'local-secret'])


def test_scan_allows_public_content():
    release.scan('pkg/readme.txt', b'public text', [b'local-secret'])


@pytest.mark.parametrize('name', ['C:/file', 'docs/file:stream', 'docs/CON.txt', 'docs/name.', 'docs//file', 'docs/./file', 'docs/agentS.md', 'docs/x/../file'])
def test_windows_and_alias_paths_rejected(name):
    assert not release.safe_name(name)


def test_hardlink_rejected(tmp_path):
    import os
    (tmp_path / 'one').write_text('data')
    os.link(tmp_path / 'one', tmp_path / 'two')
    with pytest.raises(ValueError):
        release.check_source(tmp_path, 'one')
