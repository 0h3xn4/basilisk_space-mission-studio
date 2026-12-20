## Libration-point orbits: L3 to L5, Lissajous orbits and the rotating-frame view (2026-12-20)

- New `tests/test_libration_points_and_lissajous.py` (LP-15 to LP-17) and `tests/gui/test_libration_view_widget.py` (LP-18).
- `tests/gui/test_orbit_ic_widget.py`: new `test_a_point_offers_only_its_families_and_a_lissajous_orbit_shows_its_own_fields`.
- `tests/test_libration_scenario.py`: `test_invalid_libration_fields_are_refused` uses "L6" and "vertical" as the unknown point and family (L3 and "lissajous" are valid now). New `test_a_lissajous_or_l4_run_starts_on_its_three_body_orbit` (Basilisk) and `test_the_step_from_16_to_17_only_sets_the_version`.
- `tests/test_prince_dormand.py`: `test_a_dp87_scenario_saves_and_opens_with_its_integrator` checks the saved version is the current one (at least 16), not 16 itself.
- `tests/data/scenario_hashes.json`: recorded again for schema version 18 (100 values, the `schema_version` line only).
