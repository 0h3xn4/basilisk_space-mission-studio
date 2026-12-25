## SIL test API and CI outputs (FSW review slice SW-13)

- **ST-1 Tests check a finished run.** `sil --tests` runs the scenario
  once, then calls each test function with the run. `run_until` runs to
  a time. **Why:** the program steps with the simulation, so a test that
  paused it would hold the program too; one run serves every test, and
  CI runs stay short.
- **ST-2 Signals by name, three kinds.** The criteria signals of slice
  SW-11, every result column (`result:<series>.<column>`) and every
  residual (`residual:<signal>`). **Why:** the criteria signals are the
  requirement view; the rest gives the engineer every number the run
  has, without a second naming scheme.
- **ST-3 A failed check is an AssertionError.** It names the time and
  the value that broke it. **Why:** pytest and the runner then both
  count it as a failure, and the message says where to look.
- **ST-4 One JUnit writer for `sil` and `fil test`** (`junit.py`), as
  the review's FIL plan change 4 asks. Both files are written also when
  the run fails. **Why:** CI shows a failed run as a failed test, not as
  a missing file.
- **ST-5 Running a test file runs its code**, and the help text says
  so. The command line is the user's consent, as for `fil build`.
  **Why:** a Python check is code by design; the app adds no sandbox
  that would suggest safety it cannot give.
- **ST-6 The app runs no test files yet.** It shows the criteria
  verdicts (slice SW-11). **Why:** the GUI needs a consent step for
  user code like the SIL form's; that comes with the Software area's
  test runner.
