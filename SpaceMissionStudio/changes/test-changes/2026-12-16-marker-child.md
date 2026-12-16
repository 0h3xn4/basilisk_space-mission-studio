## The style-sheet swap child is stopped by the test (2026-12-16)

On Windows CI on 2026-12-16 `develop` (`e47e549`, run 49775130863) and
PR #470 (run 49777652313) failed in the same test after its child had
printed its result: one child hung in its own exit until the 300 s
limit, the other stopped with an access violation at its own
`TerminateProcess` call (the F12-13 exit). The check itself had passed
both times. The test checks the same thing as before.

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_style_sheet_swap.py::test_a_sheet_put_back_after_a_theme_switch_does_not_crash` | the child ended itself with `TerminateProcess` (`os._exit` elsewhere) after `restyled`; the test needed `restyled` and exit code 0 | the child prints `restyled` and waits; the test reads its output and stops it on `restyled` (`tests/marker_child.py`). A child that ends or crashes before `restyled`, or hangs before it for 300 s, fails as before, with its exit code and standard error | how the child exits after its check is not what the test checks, and on Windows that exit hung or crashed. With `app.setStyleSheet(before)` in place of the helper, the test still fails (exit code -11, Linux, 2026-12-16) |
| `test_marker_child.py` (new, 6 tests) | - | the helper with plain Python children: a child that hangs after its marker passes at once (the old way reaches its time limit on it); a crash after the marker is not checked; an exit before the marker, or no marker, fails with the reason | runs the Windows failure modes on every platform |
