## Two Windows test races found at the 2.27.0 release (2026-12-16)

CI on the 2.27.0 merge (`7fb5fe2`) needed two re-runs. Each failed attempt stopped on one Windows test that had passed on the same tree in the pull request. Neither test checks less than before.

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_own_windows.py::test_the_input_differences_are_a_window_of_their_own` | set a stand-in run (`SimpleNamespace(number=1)`) at once | waits for the window's list of earlier runs (`run_history.wait_loaded()`) first | the list is read in a worker; its result came after the stand-in and passed it to `set_runs`, which reads a real run's `name` (AttributeError). Reproduced by emitting `run_history.loaded` after the stand-in |
| `test_build_journal.py` coverage child (`_in_child`), used by `test_a_read_that_runs_on_is_left_out_like_a_crash` and the coverage tests | a child that stopped before its first read failed the test | a child that crashes before its first read starts again once; a second crash, or an exit that is not a crash, fails as before, now with its exit code | the child stopped while it compiled a module in its imports, which blames no path. New test `test_a_crash_before_the_first_read_starts_the_child_again_once` fails without the change |
