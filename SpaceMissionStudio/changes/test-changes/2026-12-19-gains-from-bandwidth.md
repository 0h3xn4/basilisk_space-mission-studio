## Gains from bandwidth and damping (GD-1, 2026-12-19)

Schema version 15 and the new design group on the spacecraft form.
None checks less than before.

- `test_libration_scenario.py::test_the_step_from_13_to_14_only_sets_the_version`:
  the migrated version equals `CURRENT_SCHEMA_VERSION`, no longer also
  the literal 14 (the step from 13 to 14 itself is still checked to give
  14).
- `test_field_editability.py`: a new page `spacecraft_gain_design`
  (template 23's spacecraft with a design) claims
  `SpacecraftConfig.control_design` and `ControlDesignConfig`.
- `test_field_paths.py`: two `COUPLED` entries. A design field and the
  design's tick change `control_params.K` and `.P` (the design works them
  out), and with a design on, the inertia changes them too.
- `tests/data/scenario_hashes.json`: recorded again (100 values), as at
  every schema step: each template's `schema_version` line changed.
- `test_display_units.py`: `_NO_UNIT` names the design's **Damping
  ratio**, a value without a unit, with its reason.
