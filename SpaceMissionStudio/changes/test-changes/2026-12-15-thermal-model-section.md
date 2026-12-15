## Thermal model section (thermal review TH-02, 2026-12-15)

The thermal editor moved from the 3D model section to a section of its
own, "Thermal model" (DECISIONS TF-1). These tests check the same thing
as before; only the way they reach the editor, or the list of sections
they expect, changes.

| Test | Before | After |
|---|---|---|
| `gui/test_form_grid.py::test_the_thermal_editor_fits_the_page` | opened "Spacecraft > microsat-1 > 3D model" | opens "Spacecraft > microsat-1 > Thermal model" |
| `gui/test_tables.py` (the thermal editor's tables) | opened "Spacecraft > microsat-1 > 3D model" | opens "Spacecraft > microsat-1 > Thermal model" |
| `gui/test_tree_sections.py::test_a_spacecraft_has_a_node_per_tab_of_its_mode` | orbit-only sections without "Thermal model" | with "Thermal model" after "3D model" |
| `gui/test_workspace.py::test_the_areas_and_what_they_hold` | spacecraft sections without "Thermal model"; Results tabs without "Thermal" | with "Thermal model" after "3D model"; "Thermal" before "Compare" (TF-3) |
