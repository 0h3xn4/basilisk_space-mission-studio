## 2026-12-30: cFS, from an empty scenario

- `tests/gui/test_cfs_from_an_empty_scenario.py`: new. It makes template 56
  again with the forms of the window, and looks at the pages before there is
  a spacecraft.

- `cpp/tests/test_ground_link_run.py`: the ground tool that does not read stays
  connected until the run has ended. It left after 3 s, and on a slow computer
  the run then saw a closed connection, not a slow one.

No other test was changed, and none was removed.
