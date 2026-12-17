## Release GUI smoke test ends from outside (2026-12-17)

F12-21 changed the test children that open a `MainWindow`: the test
stops them from outside. The GUI smoke step of the release workflow's
Windows job did not change then. It still ended its own process with
`TerminateProcess`. In the Windows test jobs on 2026-12-16 (runs
49775130863 and 49777652313), that call hung or crashed after the check
had passed.

- **F12-22. The release workflow's Windows GUI smoke test uses the
  marker pattern of F12-21.** The new script `packaging/gui_smoke.py`
  runs with the runner's Python and starts the installed Python as a
  child. The child opens the main window and checks the version and the
  Inter font. Then it prints a marker and waits on its standard input. The script
  stops the child on the marker (`tests/marker_child.py`, `Popen.kill`).
- An exit, a crash or a hang (300 s) before the marker fails the step,
  with the exit code and the child's standard error. The exit after the
  marker is not checked. **Why:** a check that has
  passed must not fail on the exit of the process, and a self-ended
  process hung or crashed on Windows. The Linux job's check keeps
  `os._exit`, which skips the exit teardown on Linux and has not failed.
