## A faster app (2027-01-01)

- `tests/gui/test_value_mark_views.py`,
  `test_a_generated_constellation_is_marked_computed`: the stand-in for the
  constellation dialog has `deleteLater()` too, as each Qt dialog has. The
  window calls it now, so that the dialog gives its memory back (decision
  FAST-8). What the test checks is the same.
