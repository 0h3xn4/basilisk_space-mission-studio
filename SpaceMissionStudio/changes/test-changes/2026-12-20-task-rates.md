## Task rates (TR-R4-04 to TR-R4-09)

- `tests/test_prince_dormand.py::test_a_dp87_scenario_saves_and_opens_with_its_integrator`:
  the saved file's version is compared with `CURRENT_SCHEMA_VERSION`
  (at least 16) instead of the literal 16, as the schema steps 13 to 15
  did for their tests: schema 17 saves every file as 17.
- New: `tests/test_task_rates.py` (the rules, the schema step, the tasks
  and their models, an equal-rate run bit for bit, a run with rates, the
  export, SIL rate, digest, margins and link margin),
  `tests/gui/test_dynamics_fields.py` (the two fields).
- `tests/data/scenario_hashes.json`: every template's saved text and
  scenario hash, for the version 17 they now carry.
- New: `tests/test_gravity_order.py` (rule, saving, coefficients, a
  run at the full order bit for bit, Explain's words) and a gravity order
  test in `tests/gui/test_dynamics_fields.py`.
- `tests/test_atmosphere_tables.py::test_the_scenario_names_its_table_only_when_it_uses_one`:
  `ATMOSPHERE_TABLES` is compared with the published tables plus `user`
  (decision AT-1), which has no published file. The published tables
  are checked as before.
- New: `tests/test_user_atmosphere.py` (the table reader and its
  refusals, the rules, saving only when used, a published table copied
  as your own run bit for bit, the warning above your table, the
  constant density at two altitudes, the lifetime, Explain's words) and
  an atmosphere test in `tests/gui/test_dynamics_fields.py`.
