import json
import os
from pathlib import Path
import subprocess
import sys
import textwrap



ROOT = Path(__file__).resolve().parents[1]


def run_action(tmp_path, path):
    action = (ROOT / "action.yml").read_text(encoding="utf-8-sig")
    script = textwrap.dedent(action.split("        python3 -I - <<'PY'\n", 1)[1].split("        PY", 1)[0])
    env = dict(os.environ, BATONMARK_ACTION_PATH=str(ROOT), BATONMARK_WORKSPACE=str(tmp_path), BATONMARK_FILE=path)
    return subprocess.run([sys.executable, "-I", "-c", script], env=env, capture_output=True, timeout=10)


def test_action_verify_and_reject_paths(tmp_path):
    import hashlib
    data = b"sample"
    (tmp_path / "artifact").write_bytes(data)
    manifest = [{"path": "artifact", "sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "role": "output"}]
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    assert run_action(tmp_path, "manifest.json").returncode == 0
    (tmp_path / "artifact").write_bytes(b"tamper")
    assert run_action(tmp_path, "manifest.json").returncode != 0
    for path in ("../manifest.json", "/manifest.json", "missing", "."):
        assert run_action(tmp_path, path).returncode != 0
    try:
        (tmp_path / "link").symlink_to(tmp_path / "manifest.json")
    except OSError:
        return
    assert run_action(tmp_path, "link").returncode != 0

    (tmp_path / "dir").mkdir()
    (tmp_path / "parent").symlink_to(tmp_path / "dir", target_is_directory=True)
    assert run_action(tmp_path, "parent/file").returncode != 0
    assert run_action(tmp_path, "dir").returncode != 0
    if hasattr(os, "mkfifo"):
        os.mkfifo(tmp_path / "fifo")
        assert run_action(tmp_path, "fifo").returncode != 0


def test_action_statement_versions_and_tampering(tmp_path):
    import shutil
    for version in ("v0", "v0.2"):
        workspace = tmp_path / version
        shutil.copytree(ROOT / "fixtures" / version, workspace)
        assert run_action(workspace, "receipt.json").returncode == 0
        receipt_path = workspace / "receipt.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        receipt["predicate"]["recorder"]["version"] = "0.2.0" if version == "v0" else "0.1.0"
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        assert run_action(workspace, "receipt.json").returncode != 0
        shutil.copyfile(ROOT / "fixtures" / version / "receipt.json", receipt_path)
        (workspace / "output.txt").write_bytes(b"tampered")
        assert run_action(workspace, "receipt.json").returncode != 0
