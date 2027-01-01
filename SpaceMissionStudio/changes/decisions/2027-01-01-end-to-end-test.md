## The end-to-end test of the whole app before release 2.40.0 (2027-01-01)

Burki asked for it on 2027-01-01: test everything from end to end and fix
the faults and the weaknesses. No result of a simulation changes.

- **E2E-D1. Warn, and let the run decide.** Four set-ups get a
  warning each:
  - Sun pointing without the Sun (`attitude.sun_missing`);
  - a coarse sun sensor without the Sun (`sensors.sun_missing`);
  - actuators without an attitude mode (`attitude.no_mode`);
  - gains that are too strong (`attitude.gains_too_strong`).

  None stops a run, as for every other
  pre-run check. The gains check uses the calculated closed loop of the
  controller design, one axis at a time. No template gets this warning.
- **E2E-D2. The quick Sun-synchronous helper stays simple.** It leaves out
  the motion of the Earth's axis since 2000. In 2030 that moves the local
  time by up to half an hour a year. Its tooltip says so and names Orbit
  design, which includes it. A change would alter the orbits of scenarios
  that are made with the button.
- **E2E-D3. The content tells the format of a space-weather file.** The app
  keeps an imported file under one name, so the name cannot tell it.
- **E2E-D4. Missing reference data is no error of the run.** The window
  shows the download and logs one line, without a traceback. In offline
  mode the message stays in the Log.
- **E2E-D5. One recovery file for each running copy of the app.** It changes
  HOME-5. With one file, a second copy offered the first one's live edits
  as recovered work, and then deleted them. The files are `recovery.json`,
  `recovery-2.json` and so on, each with a lock (Qt's `QLockFile`) that
  shows whether its copy still runs. A file that a crash left behind waits
  for Restore or Discard, also over a restart.
- **E2E-D6. One place decides where a file dialog starts**
  (`gui/file_places.py`). About 60 dialogs name no folder. The module wraps
  Qt's four dialog functions at the start of the app, so a new dialog needs
  nothing for it.
- **E2E-D7. A rename on a page uses the JSON page's rename.** The page had
  its own list of what follows a new name, and the list missed the sections
  that came later. `schema/references.py` now finds the references for both.
  It also covers a batch's requirements and outcomes, a sweep's variables
  and a solve's variables and goals. The rename is one undo step.
- **E2E-D8. Compiled code always reads numbers with a decimal point.** On
  Linux, Qt gives the process the language of the desktop. Basilisk and
  SPICE then read "0.5" as 0 where that language writes a comma.
  `number_locale.py` sets only the category of the numbers back, after the
  start of the app and before each simulation is built. Texts, dates and
  the sorting of names keep the desktop's language. The app shows numbers
  with a decimal point everywhere, as before.
