## Driven arrays in the traced scene (2026-12-26)

- New `tests/test_thermal_moving_arrays.py` (8 tests, decisions MA-01 to
  MA-04). It covers shading, planet shading and the averaged exchange
  at recorded poses, and pose grouping. It also covers the solve's poses
  from the run or the initial angles, the drawn parts giving way, and the
  section version. All failed before the change.
- `tests/test_thermal_schema.py`: the refusal of a newer section now
  uses version 13, as 12 is read.
- `tests/gui/test_field_editability.py`: the ray-traced radiation of
  `_thermal_wave2` turns **Arrays** on, so that the editor can turn
  **Driven arrays** on through its widget (it needs **Arrays**).
