## 2026-12-29: cFS in the check of the packages

- `tests/test_no_ground_tool.py`: three more planted files, each with code of
  NASA cFS.
- `tests/gui/test_display_units.py`: "Relative sequences of SC" is a count, so
  its field has no unit.
- `tests/test_template_claims.py`, the recorded outputs and the hashes of template 56: the
  template, new in this version, has a radio link and a ground station.
- `cpp/tests/test_cfs_run.py`: `Ctrl+C` ends a run at real time.

No test was changed in another way or removed.
