## Every GUI test collects garbage on the GUI thread (SRelD K-44, K44-14, 2026-12-18)

- **K44-14. The fixture `_garbage_collected_on_the_gui_thread` applies to
  every test in `tests/gui`, not only to the tests marked
  `requires_gui`.** 24 files there had no mark, so Python's automatic
  collection stayed on while they ran. A worker thread that passed the
  collector's threshold then freed widgets that earlier tests in the
  same process had dropped, while the GUI thread used them. The nightly
  Windows run on develop fe3e4f8 (job 155003185785) crashed so in
  `test_thermal_pages.py::test_generate_fills_the_tables_from_the_3d_model_and_keeps_the_rest`:
  0xC0000005, the preview worker of the Generate dialog in
  `thermal.mesh.build`, the GUI thread delivering a posted event,
  "Garbage-collecting", a null pointer written in `Py_Dealloc`. The app
  is not affected: it turns the automatic collection off at its start
  (`background_threads.install`). Rationale: a GUI test runs as the app
  does; a missing mark must not bring the crash back.
  `tests/gui/test_collection_on_the_gui_thread.py` has no mark on
  purpose and checks it: before this change its preview test saw a few
  hundred collections in the worker (threshold 100).
- **The Generate dialog's `done()` stops its preview timer and cancels
  its two workers.** A change just before Generate or Cancel left the
  300 ms timer running: the preview started in the closed dialog, and
  the dialog's deletion (`deleteLater` on `finished`) then waited on the
  GUI thread until that job ended (up to about a second for a detailed
  model). The job running at the close ends unseen. Rationale: nothing
  starts in a closed dialog; no result, file format or simulation
  changes.
