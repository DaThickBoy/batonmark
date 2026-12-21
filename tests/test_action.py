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
