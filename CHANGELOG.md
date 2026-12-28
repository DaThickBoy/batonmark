# Changelog

## 0.2.1

Documentation and project setup only. Commands, receipts and verification behave as in 0.2.0. Receipts still name recorder version 0.2.0, because that value is part of the v0.2 format.

- Rewrite the README with a shorter demo, including Windows PowerShell, and move the details to a usage reference.
- Add issue forms, a pull request template, a code of conduct and setup steps for contributors.
- Link the repository, documentation, issues and changelog from the package page.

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
