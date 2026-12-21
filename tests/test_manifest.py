import pytest
from batonmark import manifest

def test_capture_and_inspect(tmp_path):
    (tmp_path / 'b').write_bytes(b'b')
    (tmp_path / 'a').write_bytes(b'a')
    items = manifest.capture(tmp_path, ['b', 'a'])
    assert [i['path'] for i in items] == ['a', 'b']
    (tmp_path / 'a').write_bytes(b'changed')
    (tmp_path / 'b').unlink()
    assert [i['status'] for i in manifest.inspect(tmp_path, items)] == ['mismatch', 'missing']

@pytest.mark.parametrize('path', ['../a', 'C:/x', 'CON.txt', 'x./a', 'a\\b', '/a'])
def test_bad_paths(tmp_path, path):
    with pytest.raises(ValueError):
        manifest.capture(tmp_path, ['missing', path])

def test_link_rejected(tmp_path):
    target = tmp_path / 'target'
    target.write_bytes(b'a')
    link = tmp_path / 'link'
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip('symlink unavailable')
    with pytest.raises(ValueError):
        manifest.capture(tmp_path, ['link'])

def test_invalid_last_never_reads(tmp_path, monkeypatch):
    from batonmark import digest
    def forbidden(*args, **kwargs):
        raise AssertionError('read before validation')
    monkeypatch.setattr(digest, 'read', forbidden)
    with pytest.raises(ValueError):
        manifest.capture(tmp_path, ['valid', '../bad'])
    items = [{'path': 'valid', 'sha256': '0' * 64, 'size': 0, 'role': 'output'},
             {'path': '../bad', 'sha256': '0' * 64, 'size': 0, 'role': 'output'}]
    with pytest.raises(ValueError):
        manifest.inspect(tmp_path, items)

def test_oversized(tmp_path, monkeypatch):
    from batonmark import digest
    (tmp_path / 'a').write_bytes(b'1234')
    monkeypatch.setattr(digest, 'MAX_FILE_BYTES', 3)
    with pytest.raises(ValueError):
        manifest.capture(tmp_path, ['a'])

def test_hardlink_rejected(tmp_path):
    import os
    (tmp_path / 'a').write_bytes(b'a')
    os.link(tmp_path / 'a', tmp_path / 'b')
    with pytest.raises(ValueError):
        manifest.capture(tmp_path, ['a'])

def test_windows_junction(tmp_path):
    import os
    import subprocess
    if os.name != 'nt':
        pytest.skip('Windows only')
    (tmp_path / 'target').mkdir()
    (tmp_path / 'target' / 'a').write_bytes(b'a')
    junction = tmp_path / 'junction'
    result = subprocess.run(['cmd', '/c', 'mklink', '/J', str(junction), str(tmp_path / 'target')], capture_output=True)
    assert result.returncode == 0
    with pytest.raises(ValueError):
        manifest.capture(tmp_path, ['junction/a'])

def test_mutation_during_read(tmp_path, monkeypatch):
    from batonmark import digest
    (tmp_path / 'a').write_bytes(b'a')
    original = digest.os.fstat
    calls = 0
    def changed(fd):
        nonlocal calls
        calls += 1
        info = original(fd)
        if calls == 2:
            (tmp_path / 'a').write_bytes(b'changed')
            info = original(fd)
        return info
    monkeypatch.setattr(digest.os, 'fstat', changed)
    with pytest.raises(ValueError):
        manifest.capture(tmp_path, ['a'])
