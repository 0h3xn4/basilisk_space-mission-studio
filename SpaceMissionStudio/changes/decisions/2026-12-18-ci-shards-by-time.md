## CI test shards by measured time (CI-5, 2026-12-18)

- **Decision CI-5: the test shards are made from measured test times.**
  `--shard K/N` (`tests/shards.py`) no longer puts a test in shard
  `crc32(node ID) mod N + 1` (CI-3). It reads
  `tests/shard_durations.json`: per platform, the seconds of each test
  that took 1 s or more in CI; any other test counts as 0.3 s. Longest
  first, each test goes to the shard with the least time so far (ties:
  the lower shard). Every process computes the same split from the same
  collected tests, so the shards stay disjoint and complete. The
  `timing` tests, which CI runs in a step of their own, are shared out
  on their own, so each shard has some (a step with no test fails with
  pytest's exit status 5). In each
  shard the tests of 30 s or more start first, and CI runs xdist with
  `--dist worksteal`, so an idle worker takes queued tests from a busy
  one. The Linux `test` job has 4 shards (was 2) and the Windows
  `platforms` job 5 (was 3). `pytest --record-durations PATH` writes each
  test's time; the "Test times" step prints the slowest tests and a
  `DURATION` line per test of a second or more, and warns about a test
  of a minute or more that the file does not know.
  `scripts/test_durations.py update` refreshes the file from those logs.
  **Why:** each push waited about 70 minutes for CI. The hash put a few
  long tests together: in December 2026 one Windows shard took 41 to 73
  minutes while another took 17, and Linux 50 to 69 against 25 to 29.
  The job set-up is 2 to 3 minutes, so caching would gain little.
- **One BLAS thread per test process in CI.** The `test` and
  `platforms` jobs set `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1`.
  **Why:** the xdist workers already keep every processor busy. With the
  long tests started first, the meshed thermal goldens (33, 34, 48) ran
  side by side and took about twice as long on Linux (template 34's
  golden 349 s alone, 658 s together): numpy's OpenBLAS starts a thread
  per processor in each worker, and the threads wait on one another
  (TM-10 found the same in the solver). The users' runs keep numpy's
  default.
- **Template 34's claim test is two tests, and repeats 2 Monte Carlo
  runs, not all 20.**
  `test_34_the_wings_turn_with_the_run_and_the_monte_carlo_keeps_the_battery_in_range`
  is now `test_34_the_wings_turn_with_the_run_and_every_case_keeps_the_battery_in_range`
  (the run and the three cases) and
  `test_34_the_hot_case_monte_carlo_keeps_the_battery_under_its_limit_and_repeats_by_seed`
  (the 20-run Monte Carlo), with the same checks. The old test showed
  that the same seed gives the same temperatures by solving the 20 runs
  a second time. The new one solves the first two runs again (the draws
  are made in run order from the seed, so they are the same draws) and
  compares them with the first two rows. The full reproducibility check
  stays in `tests/test_thermal_studies.py`. **Why:** the one test took
  23 minutes on a Linux runner and 43 on Windows, more than a whole
  shard's share. Measured locally: 25 minutes before; 11 and 5 minutes
  after, and the two run side by side. No simulation result changes.
- **The tests before a failure are in the log.** With
  `SMS_CRASH_EVIDENCE_DIR` set (CI), the controller prints, for each
  failed test, the tests its process started before it (section "tests
  before each failure", at most 40). **Why:** with new shards and work
  stealing, a test can share a process with other tests than before; a
  failure that depends on an earlier test is found from that list.
- **The theme puts its own style back under a style sheet.**
  `apply_theme` now checks that the app style it set is still in place
  even while a style sheet is set (Qt then reports the sheet's style,
  not ours). If something else replaced the style, for example a test
  teardown that calls `setStyle("Fusion")` with the sheet still on, the
  theme sets its style again. **Why:** without it, the dialog fit
  filter in that style stopped running, and later dialog tests in the
  same process found dialogs taller than the screen. The new shards
  put tests in a different order, which showed it on Windows (#502).
