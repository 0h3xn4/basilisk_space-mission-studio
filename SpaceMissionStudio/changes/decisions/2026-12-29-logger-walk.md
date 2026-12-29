## pytest walks the loggers on a copy (CI-13, 2026-12-29)

- **Decision CI-13: in the tests, the logging manager's dict of loggers
  gives a copy from `values()`.** At the start of each test phase,
  pytest 9.2 walks that dict without the logging lock
  (`_pytest.logging.catching_logs`). A start-up warm-up of the app that
  is still at work from an earlier test can add a logger meanwhile. The
  next test then failed with "dictionary changed size during iteration".
  This happened once on Windows CI (PR 637, in
  `test_maybe_run_skips_entirely_without_touching_the_worker`).
- `tests/conftest.py` puts a dict whose `values()` returns a list in the
  manager's place. Python makes that list in C under the GIL, so no other
  thread adds a logger during the copy. The app itself is not changed:
  it never walks the loggers.
- The latest pytest (9.2.0) still walks the dict this way.
