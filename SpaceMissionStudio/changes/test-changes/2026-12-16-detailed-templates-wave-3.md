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
- `tests/gui/test_typing_errors.py`: template 23 now opens with one
  warning (its thermal model's shaded faces). The problem count is read
  as "an error among the counts", not as text ending in "error". The
  cleared-name test tells the editor the user is still typing, as the
  pause test does. On the offscreen platform the window loses its
  activation about a second after opening, and 23's thermal checks now
  take that long.
- `tests/gui/test_field_editability.py::test_an_optional_groups_tick_is_applied`
  takes template 23's thermal section off first. That model takes the
  avionics' heat from the power budget's bus load. Without the budget it
  is refused, which is not what the test is about.
- `tests/test_schema_findings.py::test_the_other_limits_name_their_rules`
  takes template 26's thermal section off before renaming its camera.
  Its thermal model names the camera, and that reference was refused
  first.
- `tests/gui/test_field_editability.py`: the spacecraft_23 page takes 23's
  thermal model off with its 3D model, whose parts it names. The
  spacecraft_26 page takes 26's thermal model off, so that removing the
  camera is not refused as a broken reference.
- `tests/test_operations_schema.py::test_planned_spacecraft_settings_are_checked_against_the_spacecraft`
  takes the planned spacecraft's thermal model off with its power budget.
  The model takes the bus load's heat, and that reference was refused
  first.
