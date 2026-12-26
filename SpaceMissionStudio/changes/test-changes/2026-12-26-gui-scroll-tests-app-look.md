## GUI fit tests in the app's own look (STUDY-2, 2026-12-26)

- The scan in `tests/test_gui_size_tests_use_app_look.py` finds more
  checks: a scroll bar with room to scroll and a text that is cut. It
  also finds them in a helper the test calls.
- 10 more GUI tests take `app_look`. Among them is
  `test_thermal_page_audit.py::test_the_sweep_table_fits_the_page_at_1280`,
  which failed on Windows 4/5 on PR #559's head 24a551c. The run page
  was 1091 px wide at its least there, so it scrolled sideways.
- `test_the_sweep_table_fits_beside_the_inspector_in_the_app_s_look` is
  removed. It only called the test above with `app_look`, which that
  test now takes itself.
- Left out: the two tests that check that a workspace list lines up
  with the Scenario tree. They compare the lists with each other, not
  with a limit.
