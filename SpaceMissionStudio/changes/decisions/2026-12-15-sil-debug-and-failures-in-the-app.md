## SIL failure reports and debug mode in the app (FSW review slices SW-03 and SW-07, GUI part, 2026-12-15)

The engine and CLI part is in `docs/DECISIONS.md`, "SIL failure reports
and debug mode" (SW03-1 to SW03-6, SW07-1 to SW07-4).

- **SW03-7 (GUI part). The failure travels with the report in memory:
  `SilReport.failure` (a `SilFailure`, now in `sil.report`, with the
  message). `to_json` leaves it out and writes its message as the first
  warning**, so the CLI and **Save report...** write the same file, and
  the JSON keys stay as they were (SW03-1). **Why:** the run worker's
  `sil_report` signal and its slots keep their two arguments.
- **SW03-8. The comparison page shows a failed run's step as the first
  tile ("Stopped at step 31", t in s), its inputs on a **Last inputs**
  tab (a value sheet, equal array slots folded), and the path of the
  whole output above the program's output.** The tab is hidden for a run
  that did not fail, or that failed before the RESET.
- **SW07-5. In the app, Debug mode is a tick on the Run SIL form; it greys
  the deadline and the timeout and shows "Start through" (a command
  split as a shell would).** A wrapper that is not installed, or whose
  quotes do not close, is refused by Run with its reason. The process ID
  and the attach command stay on the progress strip for the whole run
  ("Debug mode: sat-1's flight software is process N, attach with gdb -p
  N"). **Why:** the app has no terminal for an interactive debugger, so
  the field's example starts one in its own window (`xterm -e gdb
  --args`); unlike the CLI, the app does not wait before the first step
  (a modal question from the run's thread would block it).
