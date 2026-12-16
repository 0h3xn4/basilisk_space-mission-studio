## A layout test independent of an earlier themed test (2026-12-16)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_sensor_actuator_editor.py::test_normalize_goes_under_the_boxes_when_the_line_has_no_room` | sized the dialog as shown | `theme.dialogs.room` patched to None, and the dialog 1500 px tall | after a test that applied the theme, `keep_on_screen` held the dialog to the 800 px offscreen screen (row 440 px, not 557 px), and a scroll bar took 10 px from the form; the row's own behaviour is checked as before |
