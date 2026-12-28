# Usage reference

Start with the [README](../README.md) for a short demo. This page covers the details.

## Choosing files

Select every path explicitly, and do not include sensitive content or labels. Use `attach PATH` before closing to add an output path to the scope.

- Paths already present when a task opens are captured as the before state. A path attached later has no opening snapshot.
- A deleted output is recorded as a change.
- When no output is present, the handoff becomes the subject and the receipt states that there is no output evidence.

## Checks, reviews and approvals

Checks run directly without a shell. Their output and command arguments are not stored. A nonzero exit is recorded and makes the check command fail.

A check refers to the files as they were when it ran, which can differ from the final snapshot. Do not infer that a check covers later changes.

Before closing, `batonmark review reviewer pass` and `batonmark approve owner approved` record declared verdicts. Batonmark does not verify who made them.

## Inspecting receipts

- `batonmark show RECORD_ID` prints a receipt, and `batonmark audit` checks the store and its index.
- `batonmark manifest PATH ...` prints a standalone artifact list.
- `batonmark verify FILE` inspects a JSON manifest or statement. Store that file outside the selected paths.

`verify` reports byte integrity separately from unsigned observations, reports and declarations. A successful verification does not require that any checks ran. Examine the arrays before using a receipt in a decision.

If several problems apply, a mismatch takes precedence over incomplete evidence, followed by recorded failures and stale checks.

## Retries

Use `batonmark open TASK --attempt 2` with the handoff and output options for a retry.

## Store location

The default store is outside the work directory. Select another trusted external store with `--store PATH`, and a work directory with `--root PATH`. Store contents, paths and labels can still disclose information. See [limits and recovery](LIMITS.md).

## Links to other evidence

During an open task, use `batonmark link trace TRACE_ID`, `batonmark link receipt SHA256_ID` or `batonmark link ci RUN_URL`. Links are public-safe references supplied by the caller. The verifier never fetches or authenticates them. Treat URLs and IDs as potentially identifying.

Use a nonzero 32-digit lowercase hexadecimal trace ID, a `sha256:` digest with 64 lowercase hexadecimal digits, or a GitHub Actions run URL. These synthetic references illustrate the syntax in any shell.

```sh
batonmark link trace 0123456789abcdef0123456789abcdef
batonmark link ci https://github.com/owner/repo/actions/runs/123
```

## Offline handoff example

From an installed source checkout, run `python examples/bridge_demo.py` for a synthetic handoff. No external service is contacted. The [local bridge adapter](../adapters/bridge/README.md) is optional.

## Moving to 0.2

Run `batonmark doctor` to check Python, optional Git, store placement, linked paths and estimated permissions without creating the store. A warning about missing Git is advisory.

New receipts use [predicate v0.2](../spec/task-receipt/v0.2.md). Existing v0 receipts remain readable, including in mixed stores. Upgrade every writer and reader before sharing a store, because 0.1 readers reject new statements. Keep a backup for rollback.

To verify a legacy receipt from the checkout, run `batonmark --root fixtures/v0 verify fixtures/v0/receipt.json`. Exit 0 means the selected bytes match. Editing an output causes exit 3. Exit 6 requires a check recorded against an earlier snapshot.
