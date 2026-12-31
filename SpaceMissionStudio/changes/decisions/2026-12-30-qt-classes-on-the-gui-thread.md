## Two threads make the same Qt class at the same moment (2026-12-30)

- **K44-19 (Qt's classes made before the workers):** PySide6 makes most of
  its classes at their first use. `background_threads.install()` now makes
  every class of QtCore, QtGui and QtSvg on the window's thread, before any
  worker starts (`make_qt_classes`). The ground map and the thermal plots
  paint in workers, and the help pages read images there.
- Why: a GUI test process on Linux ended with a segmentation fault (CI on
  PR 669). The window's thread and the ground map's worker were both in
  their first `drawPolygon` call, which makes `QPolygon`. The fault was in
  shiboken, where a new class is taken off the list of classes still to be
  made. In PySide6 6.11.2 that code (`incarnateType`) lets the interpreter
  go while it makes the class, and then takes it off the list; two threads
  can both do that for the same class. This is the likely cause, not a
  proven one: a script with eight threads in that call did not crash in
  400 runs.
- It costs about 30 ms once, at start-up. Most of those classes were made
  during the window's build anyway.
- Not done: `PYSIDE6_OPTION_LAZY=0`, which turns lazy loading off for every
  module. It must be set before the first import of PySide6, which the
  test runner makes before our code runs. The other Qt modules (widgets,
  web engine, Quick, OpenGL) are used on the window's thread only.
