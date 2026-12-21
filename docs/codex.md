# Five-minute Codex quickstart

The adapter requires an installed, authenticated Codex CLI. A real request can use account quota and change files. Only use it with an authorized account in a trusted workspace. Review Codex permissions, billing and configuration before starting. Batonmark never starts a model during verification.

Install `python -m pip install batonmark==0.2.0` in a fresh environment and run `batonmark doctor`. Start in a trusted Git worktree with a public-safe task.txt and a test suite. Set TASK to the authorized task locally and keep secrets off the command line. The example uses a POSIX shell.

Open one attempt and list each intended output. Use a public-safe handoff description. Replace the example paths and task argument locally. Run the independent check after generation.

```sh
batonmark open sample --handoff task.txt --output result.txt
batonmark codex -- codex exec --json --ephemeral --sandbox workspace-write "$TASK"
batonmark check --name suite -- python -m pytest
batonmark close
```

Check each command’s exit status. Preserve failures and close the attempt even when a check fails. Run `batonmark verify RECORD_ID` with the ID from close. If an intermediate child exits nonzero, inspect `failed_child_commands` and the reported codes even when the process itself returned 0. The CLI preserves the failure and close returns 5 with the saved ID. Start a new numbered attempt for another invocation.

Only one task argument, `--ephemeral`, an explicit `--model VALUE`, `--model=VALUE` or `-m VALUE`, and `--sandbox` or `-s` with `read-only` or `workspace-write` are supported after `exec --json`. Use a trusted client configuration. No model option means the requested model is unknown. Configuration overrides, working directory changes and additional directories are rejected. An error event stays visible as a failure while the runner waits for a terminal event. If the recorder stops the process, its observed exit code reflects termination and must be read with the failure reason.

The adapter spawns a native executable without a shell. It passes a limited environment for local sign-in and does not forward API key variables. Use only public labels with the model option. The receipt contains a requested model if supplied, accepted event count, starting manifest ID, process status and child-reported command exit codes. A child command can fail during successful troubleshooting. The failure remains visible. Raw JSON, prompts, tool arguments, stdout and stderr are excluded. The child may maintain its own history. Arguments may be visible to local processes.

Limits are 1 MiB per line, 16 MiB per stream, 10,000 events and 300 seconds by default. Use `batonmark codex --timeout 600 -- ...` for a longer run. Timeout cleanup applies to the direct child. Do not retry until you have checked for remaining descendants. The adapter has synthetic protocol coverage. Changes to the upstream event format may require updates.
