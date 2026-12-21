# Changelog

## 0.2.0

Upgrade verifiers before writers. Version 0.1.0 cannot read v0.2 receipts. Install the new schema from `share/batonmark/schemas/v0.2` or use the bundled verifier. For Actions, pin the released commit SHA.

- Record optional receipt digests, trace IDs and GitHub Actions run URLs in the v0.2 predicate. Verification works offline with both v0 and v0.2 receipts.
- Add an opt-in Claude Code completion hook bound to a workspace and session.
- Add `batonmark doctor` and quickstarts for Claude Code, Codex and skills.
- Distinguish a failed child command from an unsuccessful Codex process. A recorded failure still returns 5.
- Report missing declared outputs at close and return 5. Keep the receipt available for inspection.

## 0.1.0

- Introduce the v0 task predicate, Codex event summary and GitHub verification action.
- Include opt-in skills and an offline handoff example.

- Add local task receipts, artifact manifests, observed checks and offline verification.
- Add a private content-addressed store and index audit.
