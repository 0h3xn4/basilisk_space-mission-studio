## The end-to-end test before release 2.40.0 (2027-01-01, E2E-D5)

| Test | Was | Is | Why |
|---|---|---|---|
| `gui/test_home_start.py`, `test_recovered_work_is_a_card_on_home_not_a_box` | This session's autosave replaces the file of the crash | The file of the crash stays until Restore or Discard; the session writes one of its own | Two copies of the app, or other work first, lost the recovered work (E2E-19) |
