"""Command-line entry point. All successful commands emit JSON."""
import argparse
import json
from pathlib import Path
import sys
from . import canonical, manifest, receipt, verify
from .store import Store, default_path


def parser():
    p = argparse.ArgumentParser(prog="batonmark", description=__doc__)
    p.add_argument("--root", type=Path, default=Path.cwd(), help="stable artifact directory")
    p.add_argument("--store", type=Path, help="trusted private store outside the artifact directory")
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("doctor", help="check the environment without creating a store")
    sub.add_parser("claude-hook", help="consume an opt-in Stop or SessionEnd event on stdin")
    link = sub.add_parser("link", help="record an external reference without fetching it")
    link.add_argument("kind", choices=("receipt", "trace", "ci"))
    link.add_argument("value")
    for name in ("init", "close", "audit"):
        sub.add_parser(name)
    for name in ("manifest", "attach"):
        sub.add_parser(name).add_argument("paths", nargs="+")
    start = sub.add_parser("open")
    start.add_argument("task")
    start.add_argument("--attempt", type=int, default=1)
    start.add_argument("--handoff", required=True)
    start.add_argument("--claude-session", help="opt in to hook close for one Claude session UUID")
    start.add_argument("--output", action="append", default=[])
    agent = sub.add_parser("codex", help="run codex exec --json in the active task")
    agent.add_argument("--timeout", type=int, default=300)
    agent.add_argument("argv", nargs=argparse.REMAINDER)
    run = sub.add_parser("check")
    run.add_argument("--name", default="check")
    run.add_argument("--timeout", type=int, default=300)
    run.add_argument("argv", nargs=argparse.REMAINDER)
    for name in ("review", "approve"):
        vote = sub.add_parser(name)
        vote.add_argument("role")
        vote.add_argument("verdict")
    sub.add_parser("show").add_argument("record")
    sub.add_parser("verify").add_argument("record", help="record ID or JSON file")
    return p


def dispatch(a):
    op, root = a.action, a.root.absolute()
    if op == "doctor":
        from .doctor import diagnose
        return diagnose(root, a.store)
    if op == "manifest":
        return manifest.capture(root, a.paths)
    if op == "verify" and not a.record.startswith("sha256:"):
        return verify.verify(root, canonical.read(Path(a.record)))
    path = a.store or default_path(root)
    if path.resolve().is_relative_to(root.resolve()):
        raise ValueError("choose an external store")
    if op == "claude-hook":
        from .hook import handle
        return handle(root, path, sys.stdin.buffer)
    store = Store(path)
    if op == "init":
        return {"initialized": True}
    if op == "audit":
        return store.audit()
    if op == "show":
        return store.get(a.record)
    if op == "verify":
        report = verify.verify(root, store.get(a.record))
        state = store.audit()
        report["index"] = state["status"] if a.record in state["records"] else "incomplete"
        return report
    with store.session():
        if op == "open":
            return receipt.begin(root, store, a.task, a.attempt, a.handoff, a.output, a.claude_session)
        if op == "close":
            return receipt.close(root, store)
        return receipt.update(root, store, op, a)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = dispatch(args)
        if args.action == "claude-hook":
            if result.get("failures"):
                print("Batonmark saved a receipt with failures", file=sys.stderr)
                return 1
            return 0
        print(json.dumps(result, indent=2, ensure_ascii=True))
        if args.action == "doctor" and result["status"] == "error":
            return 2
        if args.action == "close" and result["failures"]:
            return 5
        if args.action == "codex" and result["failures"]:
            return 1
        if args.action == "check" and result["failure"]:
            return 1
        if args.action in ("audit", "verify"):
            statuses = {result.get(key) for key in ("status", "integrity", "index")}
            for status in ("mismatch", "incomplete"):
                if status in statuses:
                    return verify.EXIT[status]
            evidence = result.get("observed", []) + result.get("reported", [])
            if result.get("failures") or any(c["exit_code"] for c in evidence):
                return 5
            if any(c["stale"] for c in evidence):
                return 6
        return 0
    except (ValueError, OSError, TypeError, KeyError) as exc:
        if args.action == "claude-hook":
            print("Batonmark hook could not finalize the attempt", file=sys.stderr)
            return 1
        reason = str(exc) if type(exc) is ValueError else type(exc).__name__
        print(json.dumps({"error": reason}), file=sys.stderr)
        return verify.EXIT["invalid"]
