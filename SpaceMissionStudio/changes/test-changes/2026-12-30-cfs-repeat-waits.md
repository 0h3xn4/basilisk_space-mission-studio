## The cFS repeat test waits for cFS (2026-12-30)

- `tests/gui/test_cfs_window.py::test_a_run_is_repeated_without_cfs`
  failed once on Windows (develop 7e02e8c81). It sent its command as soon
  as there was a report. The link reports before cFS is connected, and a
  command sent then is lost.
- The release thread proved it: with the stand-in for cFS answering 2 s
  late, the test failed in the same way.
- The test now waits until the report has its version, as the first test
  of the file does. With the same delay it passes.
