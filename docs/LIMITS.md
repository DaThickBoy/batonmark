# Limits

Receipts are unsigned. Anyone able to change the store can rewrite records and the index. The index cannot establish that its tail has not been removed. Integrity means recorded bytes match the supplied artifacts. It does not prove correctness, authorship, execution authenticity or approval authority.

Use a trusted stable artifact root and store while capturing or verifying. Path checks reject links and unsafe paths, but filesystem operations are not race free. On Windows, concurrent replacement of files or reparse points can defeat checks between inspection and opening. Do not use an adversarial or concurrently changing tree.

Scope is explicit. Unlisted files are not captured. A check is associated with its snapshot at execution time and may be stale relative to the final snapshot. A passing exit code does not establish that the check tested a later version. The runner does not retain command arguments, output or raw logs. Independent evidence is needed to reproduce or assess the command.

The JSON schemas describe structural constraints. Runtime validation is normative and adds cross-field and manifest rules. A schema-valid document alone may fail runtime validation.

The private store is external to the work tree by default, but it contains artifact paths, labels, hashes and declared verdicts. Protect it and sanitize any export. There is no signing or replay facility.

## Recovery

The default store lives under `~/.batonmark/stores/` keyed by the resolved workspace. Find the exact path from the workspace with `python -c "from batonmark.store import default_path; print(default_path('.'))"`. Only one draft may be active at a time. Windows directory entries have no explicit durability flush. After interruption run `batonmark audit` before continuing.

If an audit reports an orphan, missing object, damaged index or torn line, stop writers. Preserve the entire old store including drafts and staging as a private read-only backup. Use `batonmark --store NEW_DIRECTORY init` with a fresh external directory. Use that same option for subsequent commands. Start a new attempt from reviewed inputs. This deliberately starts a new history.

Inspect individual surviving records with `batonmark --store OLD_DIRECTORY show RECORD_ID`. Compare their artifacts against a trusted snapshot. Keep orphan records separate from indexed history. Do not silently adopt orphans, remove the last line or assume that a draft represents completed work. If the original history is needed, restore a known-good backup into a separate directory and audit it before reuse.

## Evidence scope

Outputs without a change claim can be unchanged or attached after opening. A deletion records a prior digest. Verification checks the handoff and current outputs and does not attest historical file absence. A launcher exit describes production of a result. It cannot establish that the result passed a test. Timeouts stop the direct process only. Inspect descendants separately before retrying.

The predicate URI identifies v0 without a network request. Its main-branch page can change. Consult the release tag for the reviewed specification and keep incompatible changes under a new identifier. Future signing would need trusted signer identity and key rotation rules. An independent checkpoint would be needed to detect suffix removal. Neither is enabled.
