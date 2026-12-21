"""Verification never executes recorded commands or authenticates a recorder."""
from . import canonical, manifest, schema

EXIT = {"ok": 0, "invalid": 2, "mismatch": 3, "incomplete": 4}


def verify(root, document):
    receipt = isinstance(document, dict)
    if receipt:
        schema.validate(document)
        p = document["predicate"]
        items = [p["task"]["handoff"], *p["outputs"]]
    else:
        items = document
    rows = manifest.inspect(root, items)
    states = {row["status"] for row in rows}
    status = ("mismatch" if "mismatch" in states else
              "incomplete" if not rows or states != {"ok"} else "ok")
    result = dict(integrity=status, artifacts=rows, observed=[], reported=[],
                  declared=[], not_assessed=["correctness", "authorship", "execution authenticity"])
    if receipt:
        result["output_evidence"] = p["output_evidence"]
        result["failures"] = p["failures"]
        changed = {entry["path"] for entry in p["changes"]}
        result["outputs_without_change_claim"] = [
            item["path"] for item in p["outputs"] if item["path"] not in changed
        ]
        if "links" in p:
            result["links"] = p["links"]
            if p["links"]:
                result["links_source"] = "unsigned recorder claim"
                result["not_assessed"].append("external link contents")
        if "codex" in p:
            run = p["codex"]
            result["codex"] = {
                "observed": {key: run[key] for key in ("process_exit_code", "event_count",
                                                       "opening_manifest_id")},
                "failed_child_commands": sum(code != 0 for code in run["command_exit_codes"]),
                "declared": {"requested_model": run["requested_model"]},
                "reported": {"command_exit_codes": run["command_exit_codes"]},
                "source": "unsigned recorder claim",
            }
            result["not_assessed"].append("model actually serving the request")
        final_id = canonical.identity(items)
        for check in p["checks"]:
            result[check["level"]].append({
                **check, "source": "unsigned recorder claim",
                "stale": check["manifest_id"] != final_id,
            })
        for field in ("review", "approval"):
            result["declared"].extend({"kind": field, **entry} for entry in p[field])
    return result
