## Libration-point orbits: the fourth orbit type and frame R (2026-12-18)

- `tests/gui/test_orbit_switch.py::test_the_type_is_a_segmented_control`
  expects four buttons: "Libration point" follows the three it listed.
- `tests/test_frames.py::test_every_frame_has_a_unique_name_mnemonic_and_origin`
  expects frame R in the definitions, and
  `test_frame_rotations_are_orthonormal_and_right_handed` expects the
  fourth orbit type and checks that frame R's axes are a proper rotation.
  Nothing these tests checked before is checked less.
- Template 50 (`50_sun_earth_l2_halo_orbit.json`) joins every
  all-template test. New: its golden fingerprints
  `tests/golden/50_sun_earth_l2_halo_orbit.json` and, over its whole
  120 days, `tests/golden/long/50_sun_earth_l2_halo_orbit.json`
  (`golden_capture.LONG_SPANS` gains it), its entry in
  `tests/data/scenario_hashes.json`, and
  `tests/test_template_claims.py::test_50_halo_orbit_holds_for_three_months_then_drifts_away`.
  No other template's fingerprint or hash changes.
- `tests/test_config.py::_CHECK_CASES` gains
  `checks.long_step_libration_s` (template 50 at its 600 s step is flagged
  with the limit at 300 s).
- Template counts move from 49 to 50 with template 50:
  `tests/gui/test_home.py` (the cards and the filter's "6 of 50"),
  `tests/test_monte_carlo_statistics.py::test_no_template_has_a_false_finding`
  and `tests/test_schema_fields.py::test_used_by_gives_a_field_s_module_attributes_and_those_of_the_objects_above_it`
  (49 templates set the dry mass). Nothing checked before is checked less.
- `tests/gui/test_home_categories.py`: "Deep space and navigation" now
  holds three templates ("3 of 50"), and its first card, the one
  `test_opening_a_template_from_a_group_opens_its_file` opens, is
  template 50.
- `tests/gui/test_orbit_switch.py::test_the_type_is_a_segmented_control`
  expects the TLE button's short label "TLE" (decision LP-12).
- `tests/gui/test_json_editor.py::test_f12_goes_to_the_definition_and_ctrl_period_fixes`:
  Ctrl+. on a misspelt orbit type offers the four types, closest first
  ("libration_point" is second for "clasical"), and
  `test_typing_a_value_offers_its_choices_and_enter_inserts_one` lists
  the four orbit types the completer offers.
- `tests/test_json_refactor.py::test_a_value_that_is_not_a_choice_or_a_name_is_fixed`:
  the same four quick fixes, closest first.
- `tests/gui/test_field_editability.py::PAGES` gains `spacecraft_50`: the
  six `orbit.libration_*` fields, changed through their widgets on
  template 50's spacecraft page.
- Schema version 12: every template's `schema_version` line and so
  `tests/data/scenario_hashes.json` (98 values) are recorded again; no
  golden file of templates 01 to 48 changes.
- `tests/test_array_drive.py::test_the_step_to_11_only_sets_the_version`
  expects a version 10 file to end at the current version (12 now), not
  at 11; new `tests/test_libration_scenario.py::test_the_step_to_12_only_sets_the_version`.
- `tests/gui/test_calculation_panel.py::test_the_panel_fits_the_inspectors_width`
  takes the `app_look` fixture, so it measures the panel in the app's own
  theme (as `gui/app.py` sets it). The new tests of this change moved the
  test into a Windows worker where it was the first GUI test. There it
  measured Qt's native Windows look: 472 px wide against 340 px. CI run
  50418968487 failed so twice (`platforms (windows-latest, 5/5)`). The
  assertions are unchanged; the pattern is the one PR #384 set for layout
  tests.
