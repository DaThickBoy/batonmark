# Five-minute Claude Code quickstart

Use a trusted single-task workspace, Python 3.11+ and a Claude Code account authorized for the work. Install Batonmark in an activated environment. The optional [command hook](https://code.claude.com/docs/en/hooks) reads one JSON event from standard input. No hook is installed automatically. Review the command and use a trusted executable on PATH or its absolute path.

Save the following as a private settings file outside the workspace. The first matching Stop closes the task at the end of one turn. For multi-turn work, remove Stop and retain SessionEnd only. SessionEnd is best effort. A later event for a closed task does nothing.

```json
{
  "hooks": {
    "Stop": [{"hooks": [{"type":"command","command":"batonmark claude-hook"}]}],
    "SessionEnd": [{"hooks": [{"type":"command","command":"batonmark claude-hook"}]}]
  }
}
```

From a trusted workspace containing a public-safe task.txt, use this POSIX shell example. Set SETTINGS to the absolute path of that file of hook settings. The last line starts a real session.

```sh
python -m pip install batonmark==0.2.0
batonmark doctor
session=$(python -c 'import uuid; print(uuid.uuid4())')
batonmark open example --handoff task.txt --output result.txt --claude-session "$session"
claude --settings "$SETTINGS" --session-id "$session"
```

Perform only the planned work. To include a check, run it through `batonmark check --name suite -- python -m pytest` before the hook closes the attempt. Use the same root and default store throughout. Afterward run `batonmark audit`, find the new record ID and run `batonmark verify RECORD_ID`. If a hook was skipped, inspect the task and run `batonmark close` manually. Close can return 5 with a valid record ID when evidence includes failures.

Only the session UUID and current directory bound at open match the hook. A digest of the binding lives in the draft only. It guards against accidental cross-session closure and does not authenticate a local process. Stop events marked as already handling a stop hook are skipped. The handler reads at most 1 MiB plus one overflow byte, discards message text and never opens a transcript. It runs no commands from the payload. On failure it returns 1 without blocking the agent’s next turn. No review or approval is inferred. To opt out, omit the session option and the settings file.

A hook exit of 1 can also mean a receipt was saved with recorded failures. Inspect the audit before retrying. In PowerShell, set $session = [guid]::NewGuid().ToString() and $SETTINGS to the absolute settings path, then use the same open and claude commands. For a pre-release checkout, install with `python -m pip install .` instead.
