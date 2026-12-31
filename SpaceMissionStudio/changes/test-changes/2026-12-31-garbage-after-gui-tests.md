## A garbage collection after the window tests (2026-12-31)

- New: `tests/test_garbage_after_gui_tests.py`. A window test in a process of
  its own drops a widget, and the next test without a window must not find
  it. It fails without the change in `tests/conftest.py` (decision K44-20).
