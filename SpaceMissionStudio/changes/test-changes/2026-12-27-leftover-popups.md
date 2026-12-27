## Popups left over at the end of the window tests (2026-12-27)

`pytest_sessionfinish` in `tests/gui/conftest.py` deletes the widgets that
the tests left over. It no longer deletes popups. The list of a `QCompleter`
is one, and the completer deletes it itself. When the list went first, the
completer deleted it a second time, and the test process crashed after its
last test. No test is changed.
