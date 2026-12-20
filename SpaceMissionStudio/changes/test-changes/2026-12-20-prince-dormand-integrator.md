## Prince-Dormand 8(7) integrator, schema 16 (LRI-1 to LRI-6, 2026-12-20)

No test checks less than before.

- `test_libration_scenario.py::test_the_step_from_13_to_14_only_sets_the_version`:
  the migrated version is compared with `CURRENT_SCHEMA_VERSION`, no
  longer also with the literal 14, as the step to 15 follows it. The
  step 13 -> 14 is still checked to set 14 and change nothing else.
- `tests/data/scenario_hashes.json`: recorded again (100 values), as at
  every schema step: each template's `schema_version` line is 15.
- `test_config.py`: `_orbit_run` takes the integrator and the step
  (defaults as before: rkf45, 60 s); new cases for the three new
  parameters.
- New: `test_prince_dormand.py` (the table, the scenario rules, the
  migration, Kepler at 600 s and 1800 s, a perturbed LEO run against a
  short step, the mid-step environment built for dp87 only, the
  provenance, a run over one segment).
