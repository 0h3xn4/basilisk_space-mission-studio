## A late result of the run-list worker is ignored (2026-12-17)

The CI watch found a Windows failure on `develop` (`3f08998`, job
154068838823) in
`gui/test_own_windows.py::test_the_input_differences_are_a_window_of_their_own`,
the same AttributeError as at the 2.27.0 release. PR #468 had made the
test wait for the earlier runs (`RunHistory.wait_loaded`) before it sets
a stand-in run.

The cause was in `wait_loaded`. It disconnects the worker's `done` signal, waits for the worker and lists the runs. The
worker can send `done` before that disconnect. Qt then queues the call,
and a disconnect does not take back a queued call. A PySide6 6.11
script showed it: 200 of 200 queued calls arrived after the
disconnect.

The event loop then listed every earlier run again and sent `loaded`
again, into the stand-in run.

- **RH-1:** `RunHistory._on_loaded` does nothing when no worker waits
  (`wait_loaded` has listed the runs). Rationale: the smallest change
  that makes `wait_loaded` do what it says; a test-only change would
  leave earlier runs listed twice in the app.
- **RH-2:** the new test `gui/test_run_history_loading.py` makes the
  order of events itself: the worker ends, its call waits in the queue,
  then the wait starts. So it fails every time without the fix, on every
  platform. A repeated stress test would only make the failure likely.
