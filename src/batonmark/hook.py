"""Opt-in Claude Code completion. Never read a transcript or run a command."""
import json
import os
from pathlib import Path
from uuid import UUID

from . import canonical, receipt
from .store import Store

LIMIT = 1024 * 1024


def binding(root, session):
    if not isinstance(session, str) or str(UUID(session)) != session.lower():
        raise ValueError("expected a session UUID")
    return canonical.identity([os.path.normcase(str(root.resolve())), session.lower()])


def handle(root, path, stream):
    data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("oversized hook event")
    # Hook metadata is ordinary JSON, independent of the receipt profile.
    try:
        event = json.loads(data.decode("utf-8-sig"), object_pairs_hook=canonical._pairs,
                           parse_constant=canonical._reject)
    except RecursionError as exc:
        raise ValueError("hook event too deep") from exc
    if not isinstance(event, dict):
        raise ValueError("invalid event")
    kind = event.get("hook_event_name")
    if kind not in ("Stop", "SessionEnd"):
        return {}
    if kind == "Stop" and event.get("stop_hook_active") is not False:
        return {}
    cwd = event.get("cwd")
    # Compare strings only. Never resolve a path supplied by hook input.
    if not isinstance(cwd, str) or not os.path.isabs(cwd):
        return {}
    if os.path.normcase(os.path.normpath(cwd)) != os.path.normcase(str(root.resolve())):
        return {}
    expected = binding(root, event.get("session_id"))
    if not (path / "drafts" / "active").is_file():
        return {}
    store = Store(path)
    with store.session():
        try:
            draft = store.load_draft("active")
        except FileNotFoundError:
            return {}
        if draft.get("hook") != expected:
            return {}
        return receipt.close(root, store)
