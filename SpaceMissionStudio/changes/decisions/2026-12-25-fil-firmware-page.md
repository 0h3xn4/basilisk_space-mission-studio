## Firmware in the loop: the Firmware page (FT-1 to FT-9, 2026-12-25)

Slice FIL-09 of `docs/developer/firmware-in-the-loop-design.md`
(section 5.3). Module `gui/firmware_page.py`.

- **FT-1 The page is Software › Firmware.** It sits between Projects and
  SIL runs. Decision FIL-6 put it under Reports, which review SW-10
  moved into the Software area.
- **FT-2 The status comes from the builds folder and this session.**
  The newest `build.json` gives Not built, Built or Build failed. A test
  run of this session gives Passed or Failed. Source changed shows when
  the files differ from those of the newest build.
- **FT-3 The files are hashed in a worker.** The Source tab lists the
  `.c` and `.h` files that the patterns select, as the snapshot takes
  them. No hash runs on the GUI thread.
- **FT-4 The keys are the page's own.** Ctrl+B builds and Ctrl+Shift+B
  runs the tests, on the page only. Ctrl+Shift+T is the pointing
  budget's. A window-wide Ctrl+B would clash with the export card's.
- **FT-5 The palette's commands press the page's buttons.** Build
  firmware and Run firmware tests show the page first. So each obeys the
  same rules as its button, and neither has a key of its own.
- **FT-6 Run Tests builds first, in the same worker.** An unchanged
  project reuses its build. The cases run on the project's first wheel
  with seed 0. Stop ends the run after the case that runs.
- **FT-7 A relative folder needs a saved scenario.** The folder hangs on
  the scenario file. Until the scenario has one, Build and Run Tests stay
  off and the Source tab says so.
- **FT-8 The report shows the plot of the verdict picked.** It is the
  first plot of that case. A saved report has no series, so it shows its
  verdicts only. Export Evidence... needs the run of this session.
- **FT-9 The Scenario area keeps the firmware section.** Its editor has
  no form for it. So it holds the section as loaded and puts it back into
  each scenario it builds, as it does the operations. Before, the first
  edit dropped the projects, and a save lost them. `set_firmware` will
  take the wizard's projects.
