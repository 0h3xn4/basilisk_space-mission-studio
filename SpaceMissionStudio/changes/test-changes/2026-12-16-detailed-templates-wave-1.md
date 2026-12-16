## Detailed templates, wave 1 (2026-12-16)

- `tests/test_spacecraft_templates.py::test_sun_safe_presets_put_array_sensor_and_sun_axis_on_the_same_face`
  builds the presets with `detailed=False`: it checks the bus that
  templates 27 and 33 to 36 still fly (three wheels, three rods). The new
  `test_detailed_presets_carry_the_flight_detail` checks the presets as
  offered (decision TD-W1-1).
- `tests/test_template_claims.py`: template 07's claim test checks the
  new 35 W eclipse draw (about 20 Wh) instead of the 12 W one; template
  23's checks its new wheel speeds ("up to ~250 RPM").
- `tests/test_scenario_templates.py::test_the_complete_starter_has_budgets`
  expects 16 equipment items in template 23 (was 14): the six sun
  sensors and four wheels are now listed as such, and a magnetometer and
  a GNSS receiver were added. The mass sum check is unchanged.
- `tests/test_preset_records.py::test_the_numbers_of_a_record_by_field_names`
  expects the ESPA preset's star tracker noise of 8 arcsec (was 5): the
  presets now take the ASTRO APS datasheet value from the device catalog.
- `tests/test_navigation_error.py`: its `_template` helper clears the
  navigation errors template 07 now flies before it adds a test's own.
  The tests keep comparing the true attitude with their errors.
- `tests/test_monte_carlo.py`: the wheel friction and bias tests expect
  four wheels in template 07, so eight drawn values instead of six.
- `tests/gui/test_spacecraft_editor.py::test_every_spacecraft_preset_is_valid_in_an_orbit_only_scenario`
  is unchanged. It failed because the editor kept a preset's navigation
  errors in an orbit-only scenario; the editor now clears them there, as
  it clears comms pointing.
- `tests/gui/test_template_wizard.py::test_reaction_wheel_max_momentum_applies_to_every_wheel_uniformly`
  expects template 07's four wheels to take the typed momentum.
- `tests/test_effective_config.py::test_a_run_records_the_defaults_it_applied_and_its_wheels_values`
  removes the typed field of view from one of 07's sun sensors first.
  The SS200 now types its datasheet 110 deg, and the test still checks
  that an untyped field records the 90 deg default.
- `tests/gui/test_spacecraft_editor.py::test_list_widget_new_from_template`
  expects the 150 kg preset's four wheels and checks that its navigation
  errors survive the editor's OK.
- `tests/test_operations_attitude_resources.py::test_the_slew_model_of_the_template_spacecraft`
  expects the pyramid's torque and momentum about the weakest body axis:
  4/sqrt(3) of one wheel, so 0.115 N*m and 13.9 N*m*s.
- `tests/test_long_run.py::test_wheels_attitude_and_battery_carry_on_across_segments`
  clears the preset's navigation errors. They restart at each segment, as
  the run warns, and this test checks the state the run carries on.
- `tests/test_operations_schema.py::test_planned_spacecraft_settings_are_checked_against_the_spacecraft`
  also clears the preset's navigation errors when it takes the attitude
  control away, so the check it tests is the one that fails.
- `tests/golden_capture.py`: templates 07, 23 and 26 compare their
  attitude-driven outputs by count only on another standard library
  (`NAVIGATION_STEERED`, decision TD-W1-6). Template 23's wheel speeds
  are held to 1e-5 (`AMPLIFIED_SERIES`). The new
  `test_a_template_steered_by_large_navigation_errors_compares_its_attitude_by_shape_on_another_library`
  checks the rule. It still catches an orbit change, and a template not
  listed is still held to its tolerance.
- The same templates' run-summary figures are held to 1 % on another
  library: Windows moved 26's lowest link margin by 7.8e-5 of itself.
  The same test checks this, and that Linux still holds them to 1e-6.
