## The error of a field shows when the user leaves it (2026-12-25)

- `tests/gui/test_typing_errors.py::test_leaving_the_field_shows_the_error_at_once`
  failed once in CI (PR #555): the banner was there before the test left
  the field. On the offscreen platform the window can lose its activation,
  and a slow computer can reach the end of the pause of one second first.
  Both show the banner, as they must. The test now keeps the user in the
  field until it moves the focus, as the two tests before it do. It still
  fails when leaving the field does not show the error.
