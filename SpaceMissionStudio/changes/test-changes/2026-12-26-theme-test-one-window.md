## The style sheet test shows one main window at a time (2026-12-26)

- `tests/gui/test_theme.py::test_the_style_sheet_parses_without_qt_warnings`
  closes and deletes the light window before it builds the dark one.
  With both windows alive, a queued call now and then reached a window
  that had no such slot ("Slot 'MainWindow::' not found"). This
  happened on PR #568 (Linux) and PR #569 (Windows). The app only ever
  has one main window.
