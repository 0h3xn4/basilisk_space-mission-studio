## Results › Relative Motion (I42-13, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_reports_and_settings.py::test_every_export_is_listed_never_written_at_first` | 25 exports, the names without "Relative motion" | 26 exports, "Relative motion" among the names | the new export Results › Relative Motion › Save CSV... is listed on Exports › All exports, as every export is |

New: `test_relative_motion.py` (the Hill frame, Clohessy-Wiltshire,
`rv2hill`, keep-out passes, resampling, a real template 05 run) and
`gui/test_relative_motion_widget.py` (pair, views, keep-out setting,
time cursor, Save CSV, empty state, the tab after the 3D View).
