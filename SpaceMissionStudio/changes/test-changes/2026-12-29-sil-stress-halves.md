## SIL stress suites in halves, script export runs side by side (2026-12-29)

- New `tests/test_workflow_sil_stress_halves.py`. Every pytest step of
  the SIL stress suite job runs only its half (`--shard`). Before the
  change it failed (decision CI-15).
- `tests/test_script_export.py` runs the exported scripts and the app at
  the same time, each with its output in a file of its own. The checks
  are unchanged. A new test checks that the two runs overlap, and that a
  run that fails or passes the time limit is named.
