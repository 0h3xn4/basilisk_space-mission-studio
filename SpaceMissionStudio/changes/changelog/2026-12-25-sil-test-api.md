### Added

- **Python checks for SIL runs (FSW review slice SW-13).** `sil --tests
  FILE` runs a scenario once with the program in the loop. It then
  calls each `test_<name>(sil)` function of the file with the run. The
  run object reads signals by name and gives `assert_signal` and
  `await_signal`, and `run_until` runs a scenario up to a time. A pytest
  fixture, `sil_run`, gives the same run object.
- **JUnit XML and Markdown summaries for CI.** `sil --junit` and `sil
  --summary-md` write the criteria, `--max-error` and the tests; `fil
  test` takes both options for its cases. Both files are written also
  when a SIL run fails.
- **Checks from the SIL form.** The form's Checks field runs a test
  file on the finished run, once you tick that you trust it. The
  comparison lists each check's verdict under the criteria.
