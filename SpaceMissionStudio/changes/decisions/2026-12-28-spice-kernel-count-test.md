## KRN-1: test_multipleInterfaces counts the kernels loaded before it (2026-12-28)

The Docs Deployment job on `develop` failed 3 times in 22 runs, on
Basilisk's `test_multipleInterfaces.py` with `assert 4 == 0`. Its first step
assumed that no SPICE kernel was loaded in the pytest worker.

Cause, reproduced with the job's own build in one process:

- `tests/test_scenarioStationKeepingMultiSat.py::...[3-True]` can leave 4
  kernels loaded. They belong to objects that only the garbage collector
  frees: `gc.collect()` brings the count back to 0 (probe run 52306236169).
- The `[3-False]` case frees them when it runs after `[3-True]`. The random
  test order decides which runs last, hence 3 failures in 22 runs.
- `[3-True]` and then the original test: `assert 4 == 0` (probe runs
  52292996497 and 52302576831). The changed test passes after it and alone.

What changed:

- The test calls `gc.collect()` first. That alone frees the leftover. It
  then counts the kernels loaded, and at its end the count must be back to
  that number.
- Only this one upstream test file changes. Its comment and
  `docs/developer/upstream-sync.md` name the difference, so the next sync
  keeps it.
