## Generate dialog test waits until the dialog is idle (K44-14, 2026-12-18)

- `tests/gui/test_thermal_pages.py::test_generate_fills_the_tables_from_the_3d_model_and_keeps_the_rest`
  waits until Generate is enabled and the dialog is not busy
  (`dialog.busy()`), not only until Generate is enabled, before it
  accepts the preview. No check was removed or weakened.
- New: `tests/gui/test_collection_on_the_gui_thread.py` (no
  `requires_gui` mark on purpose) and
  `test_thermal_generate_dialog.py::test_closing_starts_and_shows_no_preview_after_it`.
  All four tests failed before decision K44-14.
