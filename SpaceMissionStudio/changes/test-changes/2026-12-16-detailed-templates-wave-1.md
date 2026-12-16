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
