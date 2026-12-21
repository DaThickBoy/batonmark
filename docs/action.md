# GitHub Action

Use a JSON manifest or statement committed to the workspace. The runner needs Python 3.11 or newer. The action runs its own source with isolated Python and checks paths relative to the workspace root.

```yaml
- uses: DaThickBoy/batonmark@v0.2.0
  with:
    file: evidence/manifest.json
```

A successful check establishes byte integrity for listed files, not correctness, authorship, or that tests ran. Review changes to both the manifest and artifacts. Pin actions to a verified commit SHA for production use.

When upgrading from v0.1.0, update the action reference and keep existing v0 receipts unchanged. The v0.2 verifier accepts both v0 and v0.2 statements; new receipts use the v0.2 predicate and include a links array. Make sure the referenced release or commit is available before updating your workflow.

Links are unverified references and are not fetched. A matching digest confirms only that workspace bytes match the receipt; it does not authenticate the receipt, its author, the linked systems, or the claims and approvals it contains. Protect the workflow and action reference as well as the evidence being checked.
