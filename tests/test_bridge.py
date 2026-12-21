import json
import subprocess
import pytest
from adapters.bridge import record as bridge


@pytest.mark.parametrize("denied,expected", [(True, "permission_denied"), (False, None)])
def test_local_job(tmp_path, monkeypatch, denied, expected):
    work, private = tmp_path / "work", tmp_path / "private"
    work.mkdir()
    (work / "runs").mkdir()
    task = work / "task.md"
    task.write_text("synthetic-content")

    def launch(cmd, **kwargs):
        assert "-Wait" in cmd
        label = cmd[cmd.index("-Name") + 1]
        data = {"is_error": False, "result": "synthetic-content", "subtype": "success",
                "permission_denials": ["synthetic-content"] if denied else []}
        (work / "runs" / f"sample-{label}.json").write_text(json.dumps(data))
        return subprocess.CompletedProcess(cmd, 0, b"Claude finished (exit 0)")

    monkeypatch.setattr(bridge.subprocess, "run", launch)
    result = bridge.record(work / "sample.ps1", work, task, private, "opus")
    assert result["integrity"] == "ok"
    doc = bridge.Store(private / "store").get(result["record"])
    assert doc["predicate"]["checks"] == []
    root = private / result["job"]
    info = json.loads((root / "summary.json").read_bytes())
    assert info["launcher"]["exit_code"] == 0
    from batonmark.cli import main
    assert main(["--root", str(root), "--store", str(private / "store"),
                 "verify", result["record"]]) == (5 if denied else 0)
    assert [f["error_class"] for f in result["failures"]] == ([expected] if denied else [])
    for path in private.rglob("*"):
        if path.is_file():
            assert b"synthetic-content" not in path.read_bytes()
    with pytest.raises(ValueError):
        bridge.record(work / "sample.ps1", work, task, work / "private", "opus")


@pytest.mark.parametrize("invalid", [b'{}', b'{"a":1,"a":2}', b'null'])
def test_invalid_result(invalid):
    with pytest.raises(ValueError):
        bridge.summary(invalid)


@pytest.mark.parametrize("exit_code,expected", [
    ("5", ["invalid_result", "nonzero_exit"]),
    ("999999999999999999", ["launch_error"]),
    ("timeout", ["timeout_child_state_unknown"]),
])
def test_bad_launch(tmp_path, monkeypatch, exit_code, expected):
    work = tmp_path / "work"
    work.mkdir()
    task = work / "task"
    task.write_bytes(b"x")

    def launch(cmd, **kwargs):
        if exit_code == "timeout":
            raise subprocess.TimeoutExpired(cmd, 3600)
        return subprocess.CompletedProcess(cmd, 0, f"Claude finished (exit {exit_code})".encode())

    monkeypatch.setattr(bridge.subprocess, "run", launch)
    result = bridge.record(work / "sample.ps1", work, task, tmp_path / "private", "opus")
    assert [f["error_class"] for f in result["failures"]] == expected


@pytest.mark.parametrize("override", [
    {"is_error": True}, {"subtype": "failed"}, {"result": "   "},
])
def test_unsuccessful(override):
    data = {"is_error": False, "result": "done", "permission_denials": [],
            "subtype": "success", **override}
    assert bridge.summary(json.dumps(data).encode())["failures"] == ["unsuccessful"]


def test_changed_handoff(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    task = work / "task"
    task.write_bytes(b"before")

    def launch(cmd, **kwargs):
        task.write_bytes(b"after")
        return subprocess.CompletedProcess(cmd, 0, b"Claude finished (exit 0)")

    monkeypatch.setattr(bridge.subprocess, "run", launch)
    result = bridge.record(work / "sample.ps1", work, task, tmp_path / "private", "opus")
    assert "handoff_changed" in [f["error_class"] for f in result["failures"]]
