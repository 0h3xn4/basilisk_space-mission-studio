## 2026-12-29: stored commands and limits in cFS

- `tests/test_cfs_files.py`: the list of the files that are written has the
  new file with entries for HK and DS.
- `cpp/tests/test_cfs_run.py`: the list of the messages has one more,
  `SMS_MONITOR`. `seconds_at` comes from another module.
- `tests/gui/test_field_editability.py`: the settings of the limits are in the
  list of the fields that the page **Scenario › NASA cFS** edits.
- `tests/test_network.py`: two more modules that import `socket`, with the
  reason of each. Neither reaches another computer.

No test was removed.
