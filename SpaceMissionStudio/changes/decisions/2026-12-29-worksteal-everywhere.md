## Every parallel suite run lets an idle worker take queued tests (CI-14, 2026-12-29)

- **Decision CI-14: each parallel run of the suite, or of its GUI part,
  uses `--dist worksteal` and names its slowest tests.** This covers the
  crash-loop GUI suite, the SIL stress suite, the newest-dependencies job
  and the Windows stack job. The main workflow already did both.
- On 2026-12-29 the crash-loop GUI suite took 118 min on one runner and
  hit its 120 min limit on the other. The day before it took 66 min.
  Both runs sat 35 to 43 min in their last few percent while other
  workers were idle. Without work stealing, tests that one worker queued
  wait for that worker.
- The slower tests came from PR 626, whose detailed models made the
  thermal solve and the window build slower (decision PERF-1 fixes the
  window). The time limit stays at 120 min.
- `tests/test_workflow_worksteal.py` checks every SpaceMissionStudio
  workflow for this.
