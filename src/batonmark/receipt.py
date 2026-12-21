"""A single active attempt per private store, with explicit artifact scope."""
import re
from . import canonical, checks, digest, manifest, schema


def label(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value):
        raise ValueError("use a short public label")
    return value


def snapshot(root, draft):
    paths = draft["paths"]
    manifest.validate([draft["handoff"]] + [
        dict(path=p, size=0, sha256="0"*64, role="output") for p in paths])
    present = []
    budget = digest.MAX_TOTAL_BYTES - draft["handoff"]["size"]
    for path in sorted(paths):
        try:
            sha, size = digest.read(root, path, min(budget, digest.MAX_FILE_BYTES))
        except FileNotFoundError:
            continue
        budget -= size
        present.append(dict(path=path, size=size, sha256=sha, role="output"))
    return present


def begin(root, store, task, attempt, handoff, paths, claude_session=None):
    try:
        store.load_draft("active")
    except FileNotFoundError:
        pass
    else:
        raise ValueError("close the active attempt first")
    if attempt < 1:
        raise ValueError("attempt must be positive")
    audit = store.audit()
    if audit["status"] != "ok":
        raise ValueError("store requires recovery, see docs/LIMITS.md")
    for record in audit["records"]:
        prior = store.get(record)["predicate"]["task"]
        if (prior["id"], prior["attempt"]) == (task, attempt):
            raise ValueError("choose a new attempt number")
    draft = dict(task=label(task), attempt=attempt, paths=paths, checks=[], failures=[],
                 review=[], approval=[], handoff=manifest.capture(root, [handoff], "input")[0])
    if claude_session is not None:
        from .hook import binding
        draft["hook"] = binding(root, claude_session)
    draft["opening_scope"] = list(paths)
    draft["before"] = snapshot(root, draft)
    store.save_draft("active", draft)
    return {"opened": task, "attempt": attempt}


def update(root, store, action, args):
    draft = store.load_draft("active")
    if action == "link":
        links = draft.setdefault("links", [])
        links.append(dict(kind=args.kind, value=args.value))
        schema.validate_links(links)
    elif action == "attach":
        draft["paths"].extend(args.paths)
        snapshot(root, draft)
    elif action in ("codex", "check"):
        items = [draft["handoff"], *snapshot(root, draft)]
        if manifest.inspect(root, [items[0]])[0]["status"] != "ok":
            raise ValueError("handoff changed")
        argv = args.argv
        if action == "codex":
            from . import codex
            if "codex" in draft:
                raise ValueError("use a new task attempt for another run")
            command = argv[1:] if argv[:1] == ["--"] else argv
            _, failures, summary = codex.run(root, command, canonical.identity(items), args.timeout)
            draft["codex"] = summary
            for failure in failures:
                failure["stage"] = "codex"
            draft["failures"].extend(failures)
            store.save_draft("active", draft)
            return {"codex": summary, "failures": failures,
                    "failed_child_commands": sum(code != 0 for code in summary["command_exit_codes"])}
        check, failure = checks.run(root, argv[1:] if argv[:1] == ["--"] else argv,
                                    args.name, canonical.identity(items), args.timeout)
        if check:
            draft["checks"].append(check)
        if failure:
            draft["failures"].append(failure)
        store.save_draft("active", draft)
        return {"check": check, "failure": failure}
    elif action in ("review", "approve"):
        field = "review" if action == "review" else "approval"
        draft[field].append(dict(role=label(args.role), verdict=label(args.verdict)))
    else:
        raise ValueError("unknown draft operation")
    store.save_draft("active", draft)
    return {"updated": action}


def close(root, store):
    draft = store.load_draft("active")
    outputs = snapshot(root, draft)
    before = {a["path"]: a["sha256"] for a in draft["before"]}
    after = {a["path"]: a["sha256"] for a in outputs}
    changes = []
    for path in sorted(draft["opening_scope"]):
        old, new = before.get(path), after.get(path)
        if old != new:
            changes.append(dict(path=path, status="D" if not new else "M" if old else "A",
                                sha256_before=old, sha256_after=new))
    missing = sorted(set(draft["paths"]) - before.keys() - after.keys())
    for path in missing:
        draft["failures"].append(dict(stage="capture", error_class="missing_output"))
    statement = schema.make(draft["task"], draft["attempt"], draft["handoff"], outputs,
                            draft["checks"], draft["failures"], changes,
                            draft["review"], draft["approval"], links=draft.get("links"))
    if "codex" in draft:
        statement["predicate"]["codex"] = draft["codex"]
    record = store.put(statement)
    store.remove_draft("active")
    return dict(record=record, output_evidence=statement["predicate"]["output_evidence"],
                failures=draft["failures"], missing_outputs=missing)
