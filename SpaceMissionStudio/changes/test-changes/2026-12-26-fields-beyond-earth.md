## Gravity and magnetic fields beyond the Earth (GF-1 to GF-5)

- `tests/test_scenario_schema.py`: the refusal of harmonics on a body
  without a field now uses the Sun, because the Moon has a field.
  The two refusals of magnetic devices around Mars are the same, with new
  names (`..._around_a_body_without_a_magnetic_field_is_rejected`).
- `tests/gui/test_propagation_setup_dialog.py`:
  `test_a_central_body_without_a_field_disables_and_clears_harmonics` uses
  the Sun instead of the Moon, for the same reason.
- `tests/test_constellation.py`: the generators use the Moon's J2 with a
  field of degree 2 or more; the case of a body without a field is the Sun.
- `tests/test_constants.py`: the J2 of the Earth and Mars is compared with
  Basilisk's constant as before. A new test compares each body's with the
  field that the run loads.
- `tests/test_gravity_field.py`: the comparison with the independent
  evaluation covers all six fields, and the node-rate run also flies
  around Jupiter. New tests: the axes of the Moon's and Mercury's fields, the
  files' hashes and the build script.
- New: `tests/test_magnetic_dipole.py`, a test of the script of a run
  around the Moon and Mercury in `tests/test_script_export.py`, and one of
  Explain's words in `tests/test_gravity_order.py`.
- `tests/data/scenario_hashes.json` is recorded again for schema 32, as at
  every schema step. `tests/test_migrations.py` has a new test of the step.
