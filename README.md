# Batonmark

**Offline receipts for work handed over by coding agents.**

[![Tests](https://github.com/DaThickBoy/batonmark/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/DaThickBoy/batonmark/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/batonmark)](https://pypi.org/project/batonmark/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://pypi.org/project/batonmark/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](https://github.com/DaThickBoy/batonmark/blob/main/LICENSE)

An agent hands you its work and says the tests passed. Did they pass on the files you are looking at now?

Batonmark records which files were handed over, which checks ran and which version of the files each check saw. Later you can verify that record offline:

- **A file changed after the handoff:** the receipt no longer matches (exit 3).
- **A file changed after the test, before the handoff:** the files match, but the passing check is marked stale (exit 6).
- **A command failed during the work:** the failure stays in the receipt (exit 5).

It is a small Python library and command-line tool. It uses only the standard library. Recording and verifying files needs no account and no network access.

## Try it in two minutes

You need Python 3.11 or later. Use a fresh virtual environment and an empty directory.

**Linux and macOS**

```sh
python -m pip install batonmark
batonmark init
printf 'Write one line\n' > task.txt
batonmark open first --handoff task.txt --output result.txt
printf 'Ready\n' > result.txt
batonmark check --name content -- python -c "from pathlib import Path; assert Path('result.txt').read_text().strip() == 'Ready'"
record=$(batonmark close | python -c "import json,sys; print(json.load(sys.stdin)['record'])")
batonmark verify "$record"        # exit 0: files match the receipt
printf 'Edited\n' > result.txt
batonmark verify "$record"        # exit 3: result.txt has changed
```

**Windows PowerShell**

```powershell
python -m pip install batonmark
batonmark init
Set-Content task.txt 'Write one line'
batonmark open first --handoff task.txt --output result.txt
Set-Content result.txt 'Ready'
batonmark check --name content -- python -c "from pathlib import Path; assert Path('result.txt').read_text().strip() == 'Ready'"
$record = (batonmark close | ConvertFrom-Json).record
batonmark verify $record          # exit 0: files match the receipt
Set-Content result.txt 'Edited'
batonmark verify $record          # exit 3: result.txt has changed
```

The second `verify` names the file that changed. This is part of its JSON output:

```json
{
  "integrity": "mismatch",
  "artifacts": [
    {"path": "task.txt", "status": "ok"},
    {"path": "result.txt", "status": "mismatch", "reason": "file longer than recorded"}
  ],
  "not_assessed": ["correctness", "authorship", "execution authenticity"]
}
```

To see a stale check, repeat the demo in another empty directory and edit `result.txt` between `check` and `close`. The files match the receipt, but `verify` exits 6.

## Use it with your tools

| Tool | What Batonmark adds | Guide |
|---|---|---|
| Codex CLI | Runs `codex exec --json` inside a task and records a short summary, including child commands that failed | [Codex quickstart](https://github.com/DaThickBoy/batonmark/blob/main/docs/codex.md) |
| Claude Code | An optional hook that closes the receipt when Claude finishes a turn or the session ends | [Claude Code quickstart](https://github.com/DaThickBoy/batonmark/blob/main/docs/claude-code.md) |
| GitHub Actions | Verifies a committed manifest or receipt without running the recorded commands | [Action guide](https://github.com/DaThickBoy/batonmark/blob/main/docs/action.md) |
| Agent skills | Templates that tell Codex or Claude Code when to open, check and close a receipt | [Skills guide](https://github.com/DaThickBoy/batonmark/blob/main/docs/skills.md) |

Every integration is opt-in. Prompts, transcripts and command output are not stored in receipts.

## What a receipt does not prove

Receipts are **unsigned**. A match means the files are the ones recorded. It does not prove that the work is correct, who did it, or that a check really ran. Anyone who can edit the store can rewrite its records. Only files you list are covered, and their paths and labels can reveal information.

Read [limits and recovery](https://github.com/DaThickBoy/batonmark/blob/main/docs/LIMITS.md) before you rely on a receipt for a decision.

## Exit codes

| Exit | Meaning |
|---|---|
| 0 | No problems detected in the requested scope |
| 1 | The check command failed |
| 2 | Invalid input, unsafe request or store error |
| 3 | A file does not match the receipt |
| 4 | Incomplete evidence or index |
| 5 | A failure was recorded. `close` still saves the receipt and prints its ID. |
| 6 | A check ran against an earlier version of the files |

## Project status

Batonmark is new and has one maintainer. Tests run on Linux, macOS and Windows with Python 3.11 and 3.12. The receipt format is versioned, and version 0.2 still reads receipts made by 0.1.

If you review work from coding agents, I would like to know where this fits and where it gets in the way. [Open an issue](https://github.com/DaThickBoy/batonmark/issues) with what you tried. Leave out private paths, prompts and credentials.

## More documentation

- [Usage reference](https://github.com/DaThickBoy/batonmark/blob/main/docs/usage.md): choosing files, links, retries, manifests and upgrading from 0.1
- [Receipt format v0.2](https://github.com/DaThickBoy/batonmark/blob/main/spec/task-receipt/v0.2.md) and a [generated example](https://github.com/DaThickBoy/batonmark/blob/main/fixtures/v0.2/receipt.json)
- [Changelog](https://github.com/DaThickBoy/batonmark/blob/main/CHANGELOG.md), [contributing](https://github.com/DaThickBoy/batonmark/blob/main/CONTRIBUTING.md), [code of conduct](https://github.com/DaThickBoy/batonmark/blob/main/CODE_OF_CONDUCT.md), [security policy](https://github.com/DaThickBoy/batonmark/blob/main/SECURITY.md) and [governance](https://github.com/DaThickBoy/batonmark/blob/main/docs/GOVERNANCE.md)

Licensed under [Apache-2.0](https://github.com/DaThickBoy/batonmark/blob/main/LICENSE).
