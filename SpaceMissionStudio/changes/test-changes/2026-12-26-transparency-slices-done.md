## The backlog has no transparency slice left to do (2026-12-26)

The slices of R6 are in "Done", so "Next release" holds no transparency
slice. Both tests are in `tests/test_transparency_records.py`.

- `test_every_release_is_in_the_backlog_as_slices_of_at_most_8_hours`
  took the first release still to do, and failed when there was none. It
  now accepts an empty list. It is also stricter: each of the 152 slices
  must be under "Next release" or in "Done".
- `test_the_transparency_slices_come_after_every_other_item` searched for
  the first slice still to do. With no slice left, it now checks that
  the sentence about the slices below is gone.
