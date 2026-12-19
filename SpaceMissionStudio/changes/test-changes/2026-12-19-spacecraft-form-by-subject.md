## The spacecraft form cut by subject (2026-12-19)

Each change is how the test reaches a section: the section has a new
name (decision SF-1). No check is weakened.

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_tree_sections.py` (all) | the sections "Orbit / mass", "Sensors / actuators", "Attitude control", "Power / propulsion / link budget", "Budget (AD10)" | Orbit, Orbit control and propulsion, Mass and drag, Attitude, Sensors and actuators, Navigation, Power, Communications; the first pending section after Orbit is Mass and drag | the new sections and build order (SF-1) |
| `gui/test_workspace.py::test_the_areas_and_what_they_hold` tree paths | five sections of an orbit-only spacecraft | its eight sections | the new sections |
| `gui/test_shell_reachability.py` row "Spacecraft › Budget (AD10) inputs" | the node "Budget (AD10)" | the node "Orbit control and propulsion" | the inputs' new section (the row's text is the 1.3.0 plan's) |
| `gui/test_forms.py`, `gui/test_wide_screen.py` | "Sensors / actuators" | "Sensors and actuators" | renamed section |
| `gui/test_typing_errors.py::_name_field` | the node ending "Orbit / mass" | the node ending " > Orbit" | renamed section (SF-3) |
| `gui/test_scenario_tree.py` | "Attitude control" shown only in full attitude | "Attitude" | renamed section |
| `tests/data/scenario_hashes.json` (data of `test_scenario_hashes.py`) | the hashes of templates 07, 23, 26 and 27 | recorded again (8 values) | their descriptions name the new sections (SF-10) |
| `test_place_names.py::_OLD_NAMES` | three old dialog names | also the old section names | stale places are found (SF-6) |
| `gui/test_attitude_workspace.py::test_open_pointing_budget_and_edit_attitude_control_go_where_they_say` | breadcrumb ends `› Attitude control` | ends `› Attitude` | the guidance mode is in the Attitude section (W0-1) |

New: `gui/test_form_subject_sections.py`;
`test_place_names.py::test_no_template_description_names_an_old_place`.
