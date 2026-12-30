## Each SIL stress suite run is split over two runners (CI-15, 2026-12-29)

- **Decision CI-15: the SIL stress workflow runs each whole-suite run on
  two Windows runners, with `--shard 1/2` and `--shard 2/2`.** The six
  default runs now take twelve jobs. The tests, the timing tests and the
  3D View tests are each shared out by their measured time (decision CI-5).
- On 2026-12-29 the suites of PR 647 took 145 to 165 min on one runner
  each. One was stopped at the 180 min limit with 100 % done, so it did
  not pass. The limit stays at 180 min.
- `tests/test_workflow_sil_stress_halves.py` checks that every pytest step
  of the suite job runs only its half.
- The script export test of template 05 runs the script and the app side
  by side instead of one after the other. One after the other, its two
  runs of 90 days took 18 to 33 min on a Windows runner.
