## Solving for values (TG-1 to TG-8, 2026-12-25)

- New `tests/test_solve.py` (38 tests). The method on plain functions:
  two goals of two variables met with one measurement; a step cut to
  its max step; a variable held at its limit; a goal no variable moves;
  a start that does not fly; more goals than variables. The goal
  quantities of a state made from its elements, a circular equatorial
  orbit, and angles missed the short way round. The section: it saves
  only what is set and reads back the same; 15 malformed sections are
  refused with their reason; a rename takes the variables and goals
  along; a version 19 file opens as 20. Reading a value gives what
  writing it wrote, and applying solved values changes a copy only.
- With Basilisk: a labelled command keeps the exact state it left; one
  burn raises an apoapsis to its Hohmann value within 0.05 m/s; GMAT's
  Hohmann transfer sample solves to the two-body burns; a solved
  inertial burn to a place and time is the `lambert_transfer` burn. The
  command prints the runs, applies the values and writes the JSON. It
  exits 5 and writes nothing when a limit holds the goal out of reach.
- `tests/gui/test_field_editability.py` and `tests/test_feature_access.py`:
  the solve's fields are on the lists of fields without a form until the
  Solve page comes (part 2 of targeting). `tests/data/scenario_hashes.json`
  is recorded again for schema 20, as at every schema step.
- `tests/test_sweep.py`: the version 17 file's test checks that it saves
  at the current version, not at 18 (renamed to
  `test_a_version_17_file_opens_without_a_sweep_and_saves_as_the_current_version`).
