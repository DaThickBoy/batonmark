# Optional local review adapter

Use only with a trusted subscription launcher and a reviewed handoff. Install the core first. Pass the launcher's script path, the project folder, the review instructions file and a dedicated private destination outside the project. The command starts a real job.

```text
python adapters/bridge/record.py --script SCRIPT --folder PROJECT --handoff FILE --private EXTERNAL_DIRECTORY --model opus
```

The launcher must accept the named PowerShell arguments used by the adapter, wait for completion and write a uniquely named JSON result under its adjacent runs directory. Inspect the result separately for evidence of actual tool use. A successful process exit alone cannot establish that the review happened.

Each job saves a descriptor with the handoff digest and a summary with the raw result digest, launcher status, duration and failure counts when available. The receipt binds those two descriptors. The launcher is the producer of the result. Its exit status is not an artifact test. Neither descriptor contains review text. The launcher controls its own logs. The adapter and live data are excluded from the core distribution.

To check the saved descriptors, use the returned job name and record ID.

```text
batonmark --root EXTERNAL_DIRECTORY/JOB --store EXTERNAL_DIRECTORY/store verify RECORD_ID
```
