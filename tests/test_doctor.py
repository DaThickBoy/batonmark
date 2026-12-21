import json
from batonmark.doctor import diagnose


def test_read_only_and_redacted(tmp_path):
    root = tmp_path / "artifacts"
    root.mkdir()
    store = tmp_path / "private" / "store"
    result = diagnose(root, store)
    assert not store.exists()
    assert result["checks"]["store_location"]["status"] == "ok"
    assert str(tmp_path) not in json.dumps(result)


def test_store_inside_root_rejected(tmp_path):
    result = diagnose(tmp_path, tmp_path / "store")
    assert result["status"] == "error"
    assert result["checks"]["store_location"]["status"] == "error"


def test_missing_root_rejected(tmp_path):
    result = diagnose(tmp_path / "missing", tmp_path / "store")
    assert result["checks"]["existing_paths"]["status"] == "error"


def test_missing_git_warns(tmp_path, monkeypatch):
    monkeypatch.setattr("batonmark.doctor.shutil.which", lambda _: None)
    result = diagnose(tmp_path, tmp_path.parent / "store")
    assert result["checks"]["git"]["status"] == "warning"
    assert result["status"] == "ok"


def test_custom_home_path_redacted(tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    result = diagnose(tmp_path, tmp_path / "private-name")
    assert "private-name" not in json.dumps(result)
    assert result["store"] == "<external store>"


def test_linked_root_rejected(tmp_path):
    import pytest
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks unavailable")
    result = diagnose(link, tmp_path / "store")
    assert result["checks"]["linked_components"]["status"] == "error"


def test_access_failure(tmp_path, monkeypatch):
    monkeypatch.setattr("batonmark.doctor.os.access", lambda *args: False)
    result = diagnose(tmp_path, tmp_path.parent / "store")
    assert result["checks"]["access"]["status"] == "error"


def test_reparse_root_rejected(tmp_path, monkeypatch):
    from types import SimpleNamespace
    original = type(tmp_path).lstat
    def fake_lstat(path):
        if path == tmp_path:
            return SimpleNamespace(st_file_attributes=0x400, st_mode=original(path).st_mode)
        return original(path)
    monkeypatch.setattr(type(tmp_path), "lstat", fake_lstat)
    result = diagnose(tmp_path, tmp_path.parent / "store")
    assert result["checks"]["linked_components"]["status"] == "error"
