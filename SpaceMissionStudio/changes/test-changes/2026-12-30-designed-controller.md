## A user's own attitude controller, without code (2026-12-30)

- New: `tests/test_designed_controller.py`: the table in the file, what is
  refused, the filters, and the calculated loop against the textbook and
  against its own poles.
- New: `cpp/tests/test_native_designed_controller.py`: the compiled law against the
  same law written out, against `mrpFeedback`, in runs, and in the exported C
  project. The workflow "SpaceMissionStudio C++" runs it on Linux and
  Windows.
- New: `tests/gui/test_controller_design.py`: the form, from a new
  spacecraft on, the charts of Control margins and the spread.
- `tests/test_controller_test.py`: the test compares with the controllers of
  the app, not with a design that is not there.
- `tests/test_fsw_chain.py`: the catalogue has one module that is not
  Basilisk's.
- `tests/test_windows_stack.py`, `tests/test_licences_tool.py`,
  `tests/test_release_workflow.py`: the second extension of Basilisk in the
  setup program and its licence entry.
- `tests/data/scenario_hashes.json`: the schema version of each template.
