## KRN-1: test_multipleInterfaces counts the kernels loaded before it (2026-12-28)

The Docs Deployment job on `develop` failed 3 times in 22 runs, on
Basilisk's `test_multipleInterfaces.py` with `assert 4 == 0`. Its first step
assumed that no SPICE kernel was loaded in the pytest worker.

Cause, reproduced with the job's own build (probe run 52292996497): after
`tests/test_scenarioStationKeepingMultiSat.py` the process keeps 4 kernels
loaded. The test then failed when it ran later in the same worker.

- The test now counts the kernels loaded at its start, after `gc.collect()`.
  At its end the count must be back to that number.
- Only this one upstream test file changes. Its comment and
  `docs/developer/upstream-sync.md` name the difference, so the next sync
  keeps it.
- Not changed: the scenario test that leaves the kernels loaded.
