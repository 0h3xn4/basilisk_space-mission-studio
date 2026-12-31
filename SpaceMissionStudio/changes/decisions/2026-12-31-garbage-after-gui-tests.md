## No window test leaves its widgets to a run (SRelD K-44, 2026-12-31)

- **K44-20. The first test without a window that comes after window tests
  starts with a garbage collection on the main thread.**
  `tests/gui/conftest.py` gives Python's automatic collection back after each
  of its files. Basilisk steps in a thread of its own, and a collection there
  deleted the dialogs that earlier window tests had dropped. A test worker
  ended with a segmentation fault in
  `test_thermal_analysis.py::test_the_cli_seeks_a_goal` (Linux, job
  163649225886). Rationale: Qt lets only the GUI thread delete a widget. The
  app is not affected, because it collects on the GUI thread from its start.
