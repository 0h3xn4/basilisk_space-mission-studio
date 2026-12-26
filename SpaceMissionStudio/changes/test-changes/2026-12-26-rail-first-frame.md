## The rail's width from the first frame (RAIL-1, 2026-12-26)

- New: `tests/gui/test_shell.py::test_the_rail_has_its_width_from_the_first_frame`.
  At 1440 x 900 the rail must have its final width right after the
  window shows. Before the fix it was 75 px there and 46 px a moment
  later.
