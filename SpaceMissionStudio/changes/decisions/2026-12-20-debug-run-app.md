## Debug run in the app (transparency R5, slices TR-R5-07, -10, -13 to -16, -20)

- **DR-13 Debug run is a run mode,** the fourth beside Single, Monte
  Carlo and SIL, chosen beside Run (the one place to choose a mode,
  audit 2026-12 UX-12). Its options are the Run page's debug page: the
  controls and the Inspect panel. In this mode, Monte Carlo "Run this
  case" runs the case in a debug run (R5-20), through
  `monte_carlo.prepare_case(debug=...)`.
- **DR-14 Keys:** Continue F5, Pause F6, Step F10, as debuggers have
  them (F5 and F10 as in Visual Studio; F6 was free). Run to has no key:
  its target is chosen beside it. Each control is off, with the reason,
  while no debug run goes or while the run's state does not allow it.
- **DR-15 The GUI never waits on the paused run.** A read goes through
  `run_worker.DebugRequests`: `DebugSession.submit` returns a future,
  and its callback (on the run's thread) emits a queued signal with the
  answer. A request made while the run is not paused is answered at
  once with the reason.
- **DR-16 Breakpoints are kept per scenario file in the user's
  settings** (`debug_run/breakpoints/` + SHA-256 of the file's path),
  not in the scenario file: no file format changes. Watches are kept
  for the app's session only.
- **DR-17 The watch plot is painted with QPainter,** not a Plotly view:
  it redraws every 250 ms while the run goes, from the theme's tokens
  and the categorical palette in fixed order, with a legend for more
  than one field.
- **DR-18 A debug run has no live 3D View.** Its pace would hold the run
  between stops, and the Run page with the Inspect panel stays shown.
- **DR-19 The payload is under the message list,** not beside it: the
  list's four columns need the page's width.
- **DR-27 The menu bar has the debug run in Run › Debug:** the mode
  (checked with the other three modes) and the four controls. Run › Run
  Mode keeps its three modes, so the menus' test stays as it is. The
  mode list beside Run has all four.
