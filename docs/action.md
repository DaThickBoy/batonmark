# GitHub Action

Use a JSON manifest or statement committed to the workspace. The runner needs Python 3.11 or newer. The action runs its own source with isolated Python and checks paths relative to the workspace root.

```yaml
- uses: DaThickBoy/batonmark@v0.1.0
  with:
    file: evidence/manifest.json
```

A successful check establishes byte integrity for listed files, not correctness, authorship, or that tests ran. Review changes to both the manifest and artifacts. Pin actions to a verified commit SHA for production use.
