## Schema 18 sensors and blinding drift (SEN-1, 2026-12-20)

- `tests/gui/test_field_editability.py`: the spacecraft form's page lists
  the new field `NavigationErrorConfig.blinded_drift_deg_h` (its
  **Drift while blinded** box). It checks one field more.
- `tests/test_prince_dormand.py::test_a_dp87_scenario_saves_and_opens_with_its_integrator`
  compares the saved version with `CURRENT_SCHEMA_VERSION` instead of 16,
  as the other schema steps' tests do.
- `tests/test_device_catalog.py`: Switzerland is a European country of
  manufacture. None checks less than before.
- `tests/gui/test_labels.py` and `tests/test_json_assist.py` list the
  three new sensor kinds among the choices. They check three choices more.
- `tests/test_sensor_models.py`: each test has a docstring (rule C-9).
