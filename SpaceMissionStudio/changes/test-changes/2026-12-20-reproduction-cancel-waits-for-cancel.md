## Reproduction cancel test: the run waits at its first checkpoint for Cancel (2026-12-20)

`test_cli_features_gui.py::test_cancel_stops_the_reproduction_and_keeps_nothing`
failed whenever it ran after `tests/gui/test_shell_chrome.py` in the same
process, and passed alone. Nothing leaked from that file broke Cancel. The
test pressed Run › Cancel run when the progress strip said "Building",
which the worker sends as a queued signal. Basilisk holds the interpreter
while it runs a chunk. The first chunk (the simulation's set-up) took
about 0.6 s, so the window handled "Building" only after it.

The rest of the 0.1-day run then took about 10 ms, and Cancel landed
before the end only when the window answered within that time. Alone, it
answered 6 ms before the end. After `test_shell_chrome.py` (more windows
and widgets still alive, more events to handle) it answered 60 ms after
the end, and the run was kept. Measured with timestamps on the worker's
steps and a native stack dump (py-spy) of the window's thread. That
thread was waiting for the interpreter during the run.

- The test now waits in the run's first progress call (on the worker
  thread) until the window has pressed Cancel, for at most 60 s. The run
  checks for Cancel right after each chunk's progress
  (`SimulationService.run_live`), so it still stops at a real checkpoint
  through the real command. Its checks are unchanged.
- New `test_cancel_stops_the_reproduction_when_the_window_answers_late`
  keeps the window busy for 2 s once the run's worker has started, longer
  than the whole run. Without the wait it failed 3 of 3 times; with it,
  it passes.
- No app code changes.
