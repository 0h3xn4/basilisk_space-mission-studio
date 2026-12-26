## Firmware in the loop: the attitude flight software built in the app (FA8-1 to FA8-6, 2026-12-25)

No test checks less than before.

- New: `test_fil_attitude.py`. Template 06 with a folder that wraps the
  exported modules flies with zero residuals and every signal written.
  The build leaves the folder as it was and is reused. The adapter part
  equals the export's files.
- The export's adapter template builds with a project's default flags,
  and the app's files give no finding. `fil build` prints the `sil`
  command, and `fil test` and `--device` are refused.
- New in `gui/test_sil_widgets.py`: a program the app built runs
  without the tick. With another hash in its record, or outside the
  app's folder, it needs the tick again.
