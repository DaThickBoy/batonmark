from io import BytesIO
import json
import subprocess
import sys
import uuid

import pytest

from batonmark import hook, receipt
from batonmark.store import Store


@pytest.fixture
def attempt(tmp_path):
    root = tmp_path / "work"
    root.mkdir()
    (root / "input").write_bytes(b"sample")
    store = Store(tmp_path / "private")
    event = dict(session_id=str(uuid.uuid4()), cwd=str(root.resolve()),
                 hook_event_name="Stop", stop_hook_active=False,
                 transcript_path="never-open", last_assistant_message="never-save")
    return root, store, event


def send(root, store, event):
    return hook.handle(root, store.path, BytesIO(json.dumps(event).encode()))


@pytest.mark.parametrize("kind", ["Stop", "SessionEnd"])
def test_opt_in_and_idempotence(attempt, kind):
    root, store, event = attempt
    event["hook_event_name"] = kind
    receipt.begin(root, store, "example", 1, "input", [], event["session_id"])
    saved = send(root, store, event)
    assert send(root, store, event) == {}
    assert store.audit()["records"] == [saved["record"]]
    for f in store.path.rglob("*"):
        if f.is_file():
            assert all(text.encode() not in f.read_bytes()
                       for text in [event["session_id"], "never-open", "never-save"])


def test_wrong_context_stays_open(attempt):
    root, store, event = attempt
    receipt.begin(root, store, "example", 1, "input", [], event["session_id"])
    for patch in [dict(session_id=str(uuid.uuid4())), dict(cwd="relative"), dict(cwd=str(root.parent)),
                  dict(hook_event_name="PostToolUse"), dict(stop_hook_active=True)]:
        assert send(root, store, {**event, **patch}) == {}
    assert store.load_draft("active")
    assert not store.audit()["records"]


def test_session_end_metadata_and_binding(attempt):
    root, store, event = attempt
    event.pop("stop_hook_active")
    event.update(hook_event_name="SessionEnd", last_assistant_message="\ud83d")
    event["extra\u00e9"] = 1.5
    receipt.begin(root, store, "example", 1, "input", [], event["session_id"].upper())
    assert send(root, store, event)["record"]


def test_concurrent_events(attempt):
    from concurrent.futures import ThreadPoolExecutor
    root, store, event = attempt
    other = root.parent / "unused"
    assert hook.handle(root, other, BytesIO(json.dumps(event).encode())) == {}
    assert not other.exists()
    receipt.begin(root, store, "example", 1, "input", [], event["session_id"])
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: send(root, store, event), range(4)))
    assert sum(bool(item) for item in results) == 1
    assert len(store.audit()["records"]) == 1


def test_manual_draft_untouched(attempt):
    root, store, event = attempt
    receipt.begin(root, store, "manual", 1, "input", [])
    assert send(root, store, event) == {}
    assert store.load_draft("active")


def test_cli_silent_and_malformed(attempt):
    root, store, event = attempt
    base = [sys.executable, "-m", "batonmark", "--root", str(root), "--store", str(store.path)]
    subprocess.run(base + ["open", "demo", "--handoff", "input", "--claude-session",
                           event["session_id"]], check=True, capture_output=True)
    for payload in [b"{}", b'{"a":1,"a":2}', b"x" * (hook.LIMIT + 1)]:
        p = subprocess.run(base + ["claude-hook"], input=payload, capture_output=True)
        assert p.returncode in (0, 1) and not p.stdout
        assert store.load_draft("active")
    p = subprocess.run(base + ["claude-hook"], input=json.dumps(event).encode(), capture_output=True)
    assert p.returncode == 0 and not p.stdout and not p.stderr
    assert len(store.audit()["records"]) == 1
