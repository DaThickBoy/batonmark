# Batonmark

batonmark records local evidence for delegated work. It captures selected artifacts, observed command exit codes and declared reviews. The core requires Python 3.11 or later and uses only the standard library.

## Two-minute demo

In an activated Python 3.11+ environment, start in the source checkout. This POSIX example creates a fresh work directory for the demo.

```sh
python -m pip install .
cd "$(mktemp -d)" || exit 1
printf 'Task description\n' > handoff.txt
batonmark init
batonmark open task-1 --handoff handoff.txt --output result.txt
printf 'Result\n' > result.txt
batonmark check --name result -- python -c "from pathlib import Path; assert Path('result.txt').read_text().strip() == 'Result'"
batonmark review reviewer pass
batonmark approve owner approved
batonmark close
```

Copy the record ID printed by `close`, then inspect and check the evidence.

```sh
id='sha256:REPLACE_WITH_THE_HEX_DIGEST'
batonmark show "$id"
batonmark verify "$id"
printf 'Changed\n' > result.txt
batonmark verify "$id"  # expected exit 3
batonmark audit
```

Use `attach PATH` before closing to add an output path to the scope. Paths already present when a task opens are captured as the before state. A path attached later has no opening snapshot. Select all paths explicitly and do not include sensitive content or labels. A deleted output is recorded as a change. When no output is present, the handoff becomes the subject and the receipt states that there is no output evidence.

Checks run directly without a shell. Their output and command arguments are not stored. A nonzero exit is recorded and makes the check command fail. A check refers to the artifact snapshot at execution time, which can differ from the final snapshot. Do not infer that a check covers later changes.

The default store is outside the work directory. You may select another trusted external store with `--store PATH` and a work directory with `--root PATH`. Store contents, paths and labels can still disclose information. Read [limitations and recovery](docs/LIMITS.md) before relying on a receipt.

## Integrations

* [Codex runner](docs/codex.md) records selected outputs and a compact summary of a JSON event stream.
* [GitHub Action](docs/action.md) verifies a workspace document without running recorded commands.
* [Codex](skills/codex/batonmark/SKILL.md) and [Claude Code](skills/claude/batonmark/SKILL.md) skill templates are opt-in. Copy the corresponding batonmark folder into your personal skills directory after review.
* Run `python examples/bridge_demo.py` from the installed source checkout for a synthetic handoff. No external service is contacted. The [local bridge adapter](adapters/bridge/README.md) is optional.

See the [v0 predicate](spec/task-receipt/v0.md) and [sample receipt](fixtures/v0/receipt.json).

## Interpreting results

`verify` reports byte integrity separately from unsigned observations, reports and declarations. A matching digest does not establish correctness or authorship. A successful verification does not require that any checks ran. Examine the arrays before using a receipt in a decision.

| Exit | Meaning |
|---|---|
| 0 | No problems detected within the requested scope |
| 1 | The check command failed |
| 2 | Invalid input, unsafe request or store error |
| 3 | Artifact mismatch, including an unsafe replacement |
| 4 | Incomplete evidence or index |
| 5 | Recorded failure or nonzero check |
| 6 | Check snapshot differs from the final artifacts |

Mismatch takes precedence over incomplete evidence, followed by recorded failures and stale checks. Use `manifest PATH ...` to print a standalone artifact list and `verify FILE` to inspect a JSON manifest or statement. Store the file outside the selected paths. Use `open TASK --attempt 2` with the handoff and output options for a retry.
