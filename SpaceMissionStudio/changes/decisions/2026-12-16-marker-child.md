## Test children end from outside (2026-12-16)

The CI watch found `develop` red on Windows at `e47e549` (run
49775130863), and the same test failed on PR #470 (run 49777652313):
`test_style_sheet_swap` printed its result, then its child hung in its
own `TerminateProcess` call or crashed at it. F12-13 had added that
call to skip Qt WebEngine's crashing exit teardown.

- **F12-21. A test child that built a `MainWindow` is stopped by the
  test, not by itself.** It prints a marker when its check has passed
  and waits on its standard input. The test reads its output
  (`tests/marker_child.run_until_marker`) and stops it on the marker
  (`Popen.kill`, which is `TerminateProcess` from another process on
  Windows). The child's exit code after the marker is not checked; an
  exit or a hang before the marker fails the test with the exit code
  and standard error. If the test's process is gone, the child's
  standard input closes and it leaves with `os._exit`. **Why:** the
  exit is not what such a test checks, and on Windows even
  `TerminateProcess` on the own process hung or crashed after the
  check had passed. This replaces F12-13 for test children. The
  release workflow's installed-GUI smoke step keeps its own
  `TerminateProcess`; it is not a pytest test.
