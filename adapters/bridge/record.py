"""Optional local adapter. Run only with a trusted subscription launcher."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
import uuid

from batonmark import canonical, manifest, schema, verify
from batonmark.store import Store


def summary(data):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("duplicate key")
        return dict(pairs)

    if len(data) > canonical.LIMIT:
        raise ValueError("oversized result")
    value = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique)
    if (not isinstance(value, dict) or type(value.get("is_error")) is not bool
            or not isinstance(value.get("permission_denials"), list)
            or not isinstance(value.get("result"), str)):
        raise ValueError("invalid result")
    failures = []
    if value["permission_denials"]:
        failures.append("permission_denied")
    if value["is_error"] or value.get("subtype") != "success" or not value["result"].strip():
        failures.append("unsuccessful")
    return {"result_sha256": hashlib.sha256(data).hexdigest(),
            "denials": len(value["permission_denials"]), "failures": failures}


def record(script, folder, handoff, private, model):
    folder, private = folder.resolve(), private.resolve()
    if private.is_relative_to(folder) or not folder.is_dir():
        raise ValueError("select an external private directory")
    name = "review-" + uuid.uuid4().hex
    root = private / name
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    store = Store(private / "store")
    source, = manifest.capture(handoff.parent, [handoff.name], "input")
    # Bind the job to its instructions without copying their content or location.
    (root / "request.json").write_bytes(canonical.dumps({"handoff_sha256": source["sha256"]}))
    task, = manifest.capture(root, ["request.json"], "input")
    command = ["powershell.exe", "-NoProfile", "-File", str(script.resolve()),
               "-Folder", str(folder), "-Name", name, "-Model", model,
               "-Prompt", f"Perform the review in {handoff.resolve()}. Return findings directly.",
               "-Wait"]
    started = time.monotonic()
    launcher = None
    info = {"failures": ["launch_error"]}
    try:
        job = subprocess.run(command, capture_output=True, timeout=3600, check=False)
        match = re.search(rb"Claude finished \(exit (-?\d+)\)", job.stdout)
        if job.returncode == 0 and match:
            if len(match[1]) > 11 or abs(int(match[1])) > 2**32:
                raise ValueError("invalid launcher status")
            exit_code = int(match[1])
            launcher = dict(exit_code=exit_code,
                            duration_ms=int((time.monotonic() - started) * 1000))
            info = {"failures": ["invalid_result"]}
            results = list((script.parent / "runs").glob(f"*-{name}.json"))
            if len(results) == 1 and not results[0].is_symlink():
                with results[0].open("rb") as stream:
                    info = summary(stream.read(canonical.LIMIT + 1))
    except subprocess.TimeoutExpired:
        info = {"failures": ["timeout_child_state_unknown"]}
    except (OSError, ValueError, RecursionError):
        pass
    # The launcher produced the result. It did not test that result.
    if launcher is not None:
        info["launcher"] = launcher
        if launcher["exit_code"]:
            info["failures"].append("nonzero_exit")
    if manifest.inspect(handoff.parent, [source])[0]["status"] != "ok":
        info["failures"].append("handoff_changed")
    (root / "summary.json").write_bytes(canonical.dumps(info))
    outputs = manifest.capture(root, ["summary.json"])
    failures = [dict(stage="bridge", error_class=s) for s in info["failures"]]
    doc = schema.make(name, 1, task, outputs, [], failures, [], [], [])
    rid = store.put(doc)
    report = verify.verify(root, store.get(rid))
    return dict(job=name, record=rid, integrity=report["integrity"], failures=failures)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("script", "folder", "handoff", "private"):
        p.add_argument("--" + arg, type=Path, required=True)
    p.add_argument("--model", default="sonnet", choices=["sonnet", "opus"])
    result = record(**vars(p.parse_args()))
    print(json.dumps(result))
    raise SystemExit(int(bool(result["failures"]) or result["integrity"] != "ok"))
