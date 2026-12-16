## Detailed templates, wave 3 (2026-12-16)

- `tests/test_template_claims.py::test_23_and_26_thermal_models_keep_every_unit_within_its_limits`
  is new (slow). It solves 23's and 26's thermal models and checks the
  ranges their descriptions give, with no case outside a limit and the
  heaters off.
- `tests/test_run_summary.py::test_a_bodys_ephemeris_is_not_a_spacecraft`
  is new. It fails before decision TD-W3-4: the recorded Sun and Earth
  made a single spacecraft's figures carry its name.
- `tests/test_golden_outputs.py::test_a_steered_template_holds_its_thermal_numbers_to_one_percent_or_a_floor_on_another_library`
  is new. It checks decision TD-W3-3, and that template 33 keeps the
  default tolerance.
- `tests/golden_capture.py`: `STEERED_THERMAL_FLOOR` (0.05) and the rule
  that uses it (decision TD-W3-3).
