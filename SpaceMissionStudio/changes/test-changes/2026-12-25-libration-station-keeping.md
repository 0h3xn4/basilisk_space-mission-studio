## Libration station keeping (2026-12-25)

- New `tests/test_libration_station_keeping.py` (LP-19 to LP-22).
- `tests/gui/test_field_editability.py`: the page `spacecraft_50` also claims `OrbitIC.libration_y_amplitude_km`, `OrbitIC.libration_z_phase_deg` (schema 18, decision LP-17), `SpacecraftConfig.libration_station_keeping` and `LibrationStationKeepingConfig`. Only claims are added; no check changes.
- `tests/test_config.py`: cases for the three `libration_station_keeping.*` parameters (the controller's burn interval, prediction horizon and step) and the area's models page. Only cases are added.
